#!/usr/bin/env python3
"""
model_detector.py - Auto-detección de tipos de modelo por extensión y contenido
Sistema inteligente para identificar automáticamente el formato del modelo
"""
import os
import mimetypes
import struct
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from interfaces import ModelDetectorInterface, ModelType, UnsupportedModelError

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ModelDetector(ModelDetectorInterface):
    """
    Auto-detector de tipos de modelo
    Identifica automáticamente el formato del modelo por extensión y contenido
    """
    
    def __init__(self):
        # Mapeo de extensiones a tipos de modelo
        self.extension_mappings = {
            # YOLO
            '.pt': ModelType.YOLO,
            '.pth': ModelType.PYTORCH,  # Podría ser YOLO o PyTorch puro
            '.weights': ModelType.YOLO,  # Darknet weights
            '.cfg': ModelType.YOLO,     # Darknet config (acompañante)
            
            # ONNX
            '.onnx': ModelType.ONNX,
            
            # TensorFlow
            '.pb': ModelType.TENSORFLOW,
            '.tflite': ModelType.TENSORFLOW,
            '.h5': ModelType.TENSORFLOW,
            '.keras': ModelType.TENSORFLOW,
            
            # OpenCV DNN
            '.caffemodel': ModelType.OPENCV_DNN,
            '.prototxt': ModelType.OPENCV_DNN,
        }
        
        # Signatures de archivos para detección por contenido
        self.file_signatures = {
            # ONNX Magic Number
            b'\x08\x01\x12': ModelType.ONNX,
            # TensorFlow SavedModel
            b'\x50\x4b\x03\x04': ModelType.TENSORFLOW,  # ZIP signature (saved_model.pb)
            # PyTorch pickle
            b'\x80\x02': ModelType.PYTORCH,
        }
    
    def detect_model_type(self, model_path: str) -> ModelType:
        """
        Detectar tipo de modelo automáticamente
        
        Args:
            model_path: Ruta al archivo del modelo
            
        Returns:
            ModelType: Tipo de modelo detectado
            
        Raises:
            UnsupportedModelError: Si el tipo no es soportado
        """
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Archivo no encontrado: {model_path}")
        
        model_path = Path(model_path)
        
        logger.info(f"🔍 Detectando tipo de modelo: {model_path.name}")
        
        # 1. Detección por extensión
        extension = model_path.suffix.lower()
        if extension in self.extension_mappings:
            detected_type = self.extension_mappings[extension]
            logger.info(f"✅ Detectado por extensión '{extension}': {detected_type.value}")
            
            # Verificación adicional para .pth (PyTorch vs YOLO)
            if extension == '.pth':
                detected_type = self._verify_pytorch_model(model_path)
            
            return detected_type
        
        # 2. Detección por contenido de archivo
        try:
            with open(model_path, 'rb') as f:
                header = f.read(16)  # Leer primeros 16 bytes
                
                for signature, model_type in self.file_signatures.items():
                    if header.startswith(signature):
                        logger.info(f"✅ Detectado por signature: {model_type.value}")
                        return model_type
        except Exception as e:
            logger.warning(f"⚠️  No se pudo leer archivo para detección por contenido: {e}")
        
        # 3. Detección por nombre de archivo (heurística)
        filename_lower = model_path.name.lower()
        
        if any(keyword in filename_lower for keyword in ['yolo', 'ultralytics']):
            logger.info("✅ Detectado por nombre (YOLO)")
            return ModelType.YOLO
        
        if any(keyword in filename_lower for keyword in ['tensorflow', 'tf']):
            logger.info("✅ Detectado por nombre (TensorFlow)")
            return ModelType.TENSORFLOW
        
        if 'pytorch' in filename_lower or 'torch' in filename_lower:
            logger.info("✅ Detectado por nombre (PyTorch)")
            return ModelType.PYTORCH
        
        # 4. Detección por estructura de directorio
        if model_path.is_dir():
            if (model_path / 'saved_model.pb').exists():
                logger.info("✅ Detectado SavedModel de TensorFlow")
                return ModelType.TENSORFLOW
        
        # Si llegamos aquí, no pudimos detectar el tipo
        logger.error(f"❌ No se pudo detectar el tipo de modelo: {model_path}")
        return ModelType.UNKNOWN
    
    def _verify_pytorch_model(self, model_path: Path) -> ModelType:
        """
        Verificar si un archivo .pth es YOLO o PyTorch genérico
        
        Args:
            model_path: Ruta al archivo .pth
            
        Returns:
            ModelType: YOLO o PYTORCH
        """
        try:
            # Intentar cargar como archivo PyTorch
            import torch
            
            # Cargar solo metadata sin cargar el modelo completo
            checkpoint = torch.load(model_path, map_location='cpu')
            
            # Verificar si tiene estructura típica de YOLO
            if isinstance(checkpoint, dict):
                # Buscar claves típicas de YOLO
                yolo_keys = ['model', 'epoch', 'best_fitness', 'optimizer']
                if any(key in checkpoint for key in yolo_keys):
                    logger.info("✅ Verificado como modelo YOLO (.pth)")
                    return ModelType.YOLO
                
                # Buscar estructura de clases YOLO
                if 'model' in checkpoint:
                    model_keys = str(checkpoint['model'].keys()) if hasattr(checkpoint['model'], 'keys') else str(checkpoint['model'])
                    if 'Detect' in model_keys or 'SPPF' in model_keys:
                        logger.info("✅ Verificado como modelo YOLO por estructura")
                        return ModelType.YOLO
            
            logger.info("✅ Verificado como modelo PyTorch genérico")
            return ModelType.PYTORCH
            
        except Exception as e:
            logger.warning(f"⚠️  No se pudo verificar archivo .pth: {e}")
            # Por defecto, asumir YOLO para .pth
            return ModelType.YOLO
    
    def get_adapter_for_model(self, model_path: str) -> Optional['UniversalModelInterface']:
        """
        Obtener adaptador apropiado para el modelo
        
        Args:
            model_path: Ruta al archivo del modelo
            
        Returns:
            UniversalModelInterface: Adaptador apropiado o None
        """
        try:
            model_type = self.detect_model_type(model_path)
            
            if model_type == ModelType.UNKNOWN:
                logger.error(f"❌ Tipo de modelo desconocido: {model_path}")
                return None
            
            # Importar adaptador dinámicamente para evitar dependencias circulares
            return self._create_adapter(model_type)
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo adaptador para {model_path}: {e}")
            return None
    
    def _create_adapter(self, model_type: ModelType) -> Optional['UniversalModelInterface']:
        """
        Crear adaptador según el tipo de modelo
        
        Args:
            model_type: Tipo de modelo
            
        Returns:
            UniversalModelInterface: Adaptador apropiado
        """
        try:
            if model_type == ModelType.YOLO:
                from model_adapters import YOLOAdapter
                logger.info("🎯 Creando adaptador YOLO")
                return YOLOAdapter()
            
            elif model_type == ModelType.TENSORFLOW:
                from model_adapters import TensorFlowAdapter
                logger.info("🧠 Creando adaptador TensorFlow")
                return TensorFlowAdapter()
            
            elif model_type == ModelType.PYTORCH:
                from model_adapters import PyTorchAdapter
                logger.info("🔥 Creando adaptador PyTorch")
                return PyTorchAdapter()
            
            elif model_type == ModelType.ONNX:
                from model_adapters import ONNXAdapter
                logger.info("⚡ Creando adaptador ONNX")
                return ONNXAdapter()
            
            elif model_type == ModelType.OPENCV_DNN:
                from model_adapters import OpenCVDNNAdapter
                logger.info("👁️  Creando adaptador OpenCV DNN")
                return OpenCVDNNAdapter()
            
            else:
                logger.error(f"❌ Adaptador no implementado para: {model_type}")
                return None
                
        except ImportError as e:
            logger.error(f"❌ No se pudo importar adaptador para {model_type}: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Error creando adaptador para {model_type}: {e}")
            return None
    
    def get_model_info_preview(self, model_path: str) -> Dict[str, Any]:
        """
        Obtener información básica del modelo sin cargarlo completamente
        
        Args:
            model_path: Ruta al archivo del modelo
            
        Returns:
            Dict: Información básica del modelo
        """
        info = {
            'path': model_path,
            'exists': os.path.exists(model_path),
            'size_mb': 0,
            'detected_type': ModelType.UNKNOWN,
            'error': None
        }
        
        try:
            if info['exists']:
                # Tamaño del archivo
                info['size_mb'] = os.path.getsize(model_path) / (1024 * 1024)
                
                # Tipo detectado
                info['detected_type'] = self.detect_model_type(model_path)
                
                logger.info(f"📋 Preview - {Path(model_path).name}: "
                           f"{info['detected_type'].value}, {info['size_mb']:.1f}MB")
            else:
                info['error'] = 'Archivo no encontrado'
                
        except Exception as e:
            info['error'] = str(e)
            logger.error(f"❌ Error obteniendo preview de {model_path}: {e}")
        
        return info
    
    def list_supported_extensions(self) -> Dict[ModelType, list]:
        """
        Obtener lista de extensiones soportadas por tipo
        
        Returns:
            Dict: Mapping de tipo a lista de extensiones
        """
        supported = {}
        
        for ext, model_type in self.extension_mappings.items():
            if model_type not in supported:
                supported[model_type] = []
            supported[model_type].append(ext)
        
        return supported
    
    def is_supported_model(self, model_path: str) -> bool:
        """
        Verificar si el modelo es soportado
        
        Args:
            model_path: Ruta al archivo del modelo
            
        Returns:
            bool: True si es soportado
        """
        try:
            detected_type = self.detect_model_type(model_path)
            return detected_type != ModelType.UNKNOWN
        except:
            return False

# Función de utilidad para uso directo
def detect_model_type_quick(model_path: str) -> ModelType:
    """
    Función de conveniencia para detección rápida
    
    Args:
        model_path: Ruta al modelo
        
    Returns:
        ModelType: Tipo detectado
    """
    detector = ModelDetector()
    return detector.detect_model_type(model_path)

def get_adapter_quick(model_path: str) -> Optional['UniversalModelInterface']:
    """
    Función de conveniencia para obtener adaptador rápido
    
    Args:
        model_path: Ruta al modelo
        
    Returns:
        UniversalModelInterface: Adaptador o None
    """
    detector = ModelDetector()
    return detector.get_adapter_for_model(model_path)

# Función de test
def test_model_detection(model_paths: list):
    """
    Función para probar detección en múltiples modelos
    
    Args:
        model_paths: Lista de rutas a modelos
    """
    detector = ModelDetector()
    
    print("\n🧪 PROBANDO DETECCIÓN DE MODELOS")
    print("=" * 50)
    
    for path in model_paths:
        try:
            print(f"\n📁 {path}")
            info = detector.get_model_info_preview(path)
            
            if info['exists']:
                print(f"   ✅ Tipo: {info['detected_type'].value}")
                print(f"   📊 Tamaño: {info['size_mb']:.1f}MB")
                
                adapter = detector.get_adapter_for_model(path)
                if adapter:
                    print(f"   🔧 Adaptador: {type(adapter).__name__}")
                else:
                    print(f"   ❌ Sin adaptador disponible")
            else:
                print(f"   ❌ {info['error']}")
                
        except Exception as e:
            print(f"   ❌ Error: {e}")
    
    print("\n📋 EXTENSIONES SOPORTADAS:")
    supported = detector.list_supported_extensions()
    for model_type, extensions in supported.items():
        print(f"   {model_type.value}: {', '.join(extensions)}")

if __name__ == "__main__":
    # Ejemplo de uso
    test_paths = [
        "yolo_textiles.pt",
        "modelo_tensorflow.pb",
        "red_pytorch.pth",
        "detector.onnx"
    ]
    
    test_model_detection(test_paths)