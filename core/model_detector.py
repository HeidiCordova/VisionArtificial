#!/usr/bin/env python3
"""
model_detector.py - Auto-detector de tipos de modelos
Identifica automáticamente el formato y tipo de modelo por extensión y contenido
"""
import os
import struct
from pathlib import Path
from typing import Optional, Dict, List
import logging

from .interfaces import ModelDetectorInterface, ModelInfo

class UniversalModelDetector(ModelDetectorInterface):
    """Auto-detector universal de modelos de IA"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Mapeo de extensiones a tipos de modelo
        self.extension_mapping = {
            # YOLO/Ultralytics
            '.pt': 'yolo',
            '.pth': 'pytorch',  # Puede ser YOLO o PyTorch genérico
            '.weights': 'darknet',
            
            # TensorFlow
            '.pb': 'tensorflow',
            '.h5': 'tensorflow',
            '.tflite': 'tensorflow_lite',
            '.savedmodel': 'tensorflow',
            
            # ONNX
            '.onnx': 'onnx',
            
            # PyTorch
            '.pkl': 'pytorch',
            '.pickle': 'pytorch',
            
            # OpenVINO
            '.xml': 'openvino',
            '.bin': 'openvino',
            
            # TensorRT
            '.engine': 'tensorrt',
            '.plan': 'tensorrt'
        }
        
        # Mapeo de frameworks
        self.framework_mapping = {
            'yolo': 'ultralytics',
            'darknet': 'darknet',
            'tensorflow': 'tensorflow',
            'tensorflow_lite': 'tensorflow',
            'pytorch': 'torch',
            'onnx': 'onnxruntime',
            'openvino': 'openvino',
            'tensorrt': 'tensorrt'
        }
    
    def detect_model_type(self, model_path: str) -> Optional[ModelInfo]:
        """
        Detectar tipo de modelo automáticamente
        
        Args:
            model_path: Ruta al archivo del modelo
            
        Returns:
            ModelInfo con información detectada o None si no se pudo detectar
        """
        if not os.path.exists(model_path):
            self.logger.error(f"❌ Archivo de modelo no encontrado: {model_path}")
            return None
        
        try:
            path_obj = Path(model_path)
            file_extension = path_obj.suffix.lower()
            
            self.logger.info(f"🔍 Detectando modelo: {model_path}")
            self.logger.info(f"📄 Extensión: {file_extension}")
            
            # Detección por extensión
            model_type = self._detect_by_extension(file_extension)
            
            if not model_type:
                # Detección por contenido si falla la extensión
                model_type = self._detect_by_content(model_path)
            
            if not model_type:
                self.logger.warning(f"⚠️  No se pudo detectar tipo de modelo para: {model_path}")
                return None
            
            # Crear información del modelo
            model_info = ModelInfo(
                file_path=model_path,
                model_type=model_type,
                format=file_extension.lstrip('.'),
                framework=self.framework_mapping.get(model_type, 'unknown'),
                metadata={}
            )
            
            # Intentar extraer información adicional
            self._extract_additional_info(model_info)
            
            self.logger.info(f"✅ Modelo detectado: {model_type} ({model_info.framework})")
            return model_info
            
        except Exception as e:
            self.logger.error(f"❌ Error detectando modelo: {e}")
            return None
    
    def _detect_by_extension(self, extension: str) -> Optional[str]:
        """Detectar tipo por extensión de archivo"""
        return self.extension_mapping.get(extension)
    
    def _detect_by_content(self, model_path: str) -> Optional[str]:
        """
        Detectar tipo por contenido del archivo
        Útil para archivos sin extensión o con extensión incorrecta
        """
        try:
            with open(model_path, 'rb') as f:
                # Leer primeros bytes para identificar formato
                header = f.read(16)
                
                # ONNX: Comienza con magic number
                if header.startswith(b'\x08\x01\x12'):
                    return 'onnx'
                
                # TensorFlow SavedModel
                if b'tensorflow' in header.lower():
                    return 'tensorflow'
                
                # PyTorch: Comienza con número mágico de pickle
                if header.startswith(b'\x80\x02'):
                    # Puede ser PyTorch o YOLO (que usa PyTorch)
                    return self._detect_pytorch_variant(model_path)
                
                # TensorFlow Lite
                if header.startswith(b'TFL3'):
                    return 'tensorflow_lite'
                
        except Exception as e:
            self.logger.warning(f"⚠️  Error leyendo contenido del modelo: {e}")
        
        return None
    
    def _detect_pytorch_variant(self, model_path: str) -> str:
        """
        Distinguir entre PyTorch genérico y YOLO
        """
        try:
            # Intentar cargar como torch para inspeccionar estructura
            import torch
            
            try:
                model_data = torch.load(model_path, map_location='cpu')
                
                # Verificar si tiene estructura típica de YOLO
                if isinstance(model_data, dict):
                    # YOLO suele tener estas claves
                    yolo_keys = ['model', 'epoch', 'date', 'imgsz', 'names']
                    if any(key in model_data for key in yolo_keys):
                        return 'yolo'
                    
                    # Verificar nombres de clases típicos de YOLO
                    if 'names' in model_data:
                        names = model_data['names']
                        if isinstance(names, dict) and len(names) > 0:
                            # COCO classes típicas
                            coco_classes = ['person', 'bicycle', 'car', 'motorcycle', 'airplane']
                            if any(cls in str(names.values()) for cls in coco_classes):
                                return 'yolo'
                
                return 'pytorch'
                
            except:
                # Si falla la carga con torch, asumir PyTorch genérico
                return 'pytorch'
                
        except ImportError:
            self.logger.warning("⚠️  PyTorch no disponible para detección detallada")
            return 'pytorch'
    
    def _extract_additional_info(self, model_info: ModelInfo):
        """Extraer información adicional del modelo según su tipo"""
        try:
            if model_info.model_type == 'yolo':
                self._extract_yolo_info(model_info)
            elif model_info.model_type == 'tensorflow':
                self._extract_tensorflow_info(model_info)
            elif model_info.model_type == 'onnx':
                self._extract_onnx_info(model_info)
            elif model_info.model_type == 'pytorch':
                self._extract_pytorch_info(model_info)
                
        except Exception as e:
            self.logger.warning(f"⚠️  No se pudo extraer información adicional: {e}")
    
    def _extract_yolo_info(self, model_info: ModelInfo):
        """Extraer información específica de modelos YOLO"""
        try:
            import torch
            model_data = torch.load(model_info.file_path, map_location='cpu')
            
            if isinstance(model_data, dict):
                # Extraer nombres de clases
                if 'names' in model_data:
                    model_info.classes = list(model_data['names'].values())
                
                # Extraer tamaño de imagen
                if 'imgsz' in model_data:
                    imgsz = model_data['imgsz']
                    if isinstance(imgsz, (list, tuple)) and len(imgsz) >= 2:
                        model_info.input_shape = (imgsz[0], imgsz[1], 3)
                
                # Extraer versión y metadata
                model_info.metadata.update({
                    'epoch': model_data.get('epoch'),
                    'date': model_data.get('date'),
                    'imgsz': model_data.get('imgsz'),
                    'model_summary': str(model_data.get('model', {}).get('yaml', ''))[:100]
                })
                
        except Exception as e:
            self.logger.warning(f"⚠️  Error extrayendo info YOLO: {e}")
    
    def _extract_onnx_info(self, model_info: ModelInfo):
        """Extraer información específica de modelos ONNX"""
        try:
            import onnx
            model = onnx.load(model_info.file_path)
            
            # Extraer forma de entrada
            if model.graph.input:
                input_shape = []
                for dim in model.graph.input[0].type.tensor_type.shape.dim:
                    input_shape.append(dim.dim_value if dim.dim_value > 0 else -1)
                model_info.input_shape = tuple(input_shape)
            
            # Extraer metadata
            model_info.metadata.update({
                'ir_version': model.ir_version,
                'producer_name': model.producer_name,
                'producer_version': model.producer_version,
                'num_inputs': len(model.graph.input),
                'num_outputs': len(model.graph.output)
            })
            
        except Exception as e:
            self.logger.warning(f"⚠️  Error extrayendo info ONNX: {e}")
    
    def _extract_tensorflow_info(self, model_info: ModelInfo):
        """Extraer información específica de modelos TensorFlow"""
        try:
            if model_info.format == 'h5':
                import tensorflow as tf
                model = tf.keras.models.load_model(model_info.file_path, compile=False)
                
                if model.input_shape:
                    model_info.input_shape = model.input_shape
                
                model_info.metadata.update({
                    'num_layers': len(model.layers),
                    'total_params': model.count_params()
                })
                
        except Exception as e:
            self.logger.warning(f"⚠️  Error extrayendo info TensorFlow: {e}")
    
    def _extract_pytorch_info(self, model_info: ModelInfo):
        """Extraer información específica de modelos PyTorch"""
        try:
            import torch
            model_data = torch.load(model_info.file_path, map_location='cpu')
            
            if isinstance(model_data, dict):
                # Contar parámetros
                total_params = 0
                for key, tensor in model_data.items():
                    if isinstance(tensor, torch.Tensor):
                        total_params += tensor.numel()
                
                model_info.metadata.update({
                    'total_params': total_params,
                    'keys': list(model_data.keys())[:10]  # Primeras 10 claves
                })
                
        except Exception as e:
            self.logger.warning(f"⚠️  Error extrayendo info PyTorch: {e}")
    
    def get_supported_formats(self) -> List[str]:
        """Obtener lista de formatos soportados"""
        return list(self.extension_mapping.keys())
    
    def is_supported_format(self, file_path: str) -> bool:
        """Verificar si el formato del archivo es soportado"""
        extension = Path(file_path).suffix.lower()
        return extension in self.extension_mapping
    
    def get_model_summary(self, model_path: str) -> Dict[str, any]:
        """Obtener resumen completo del modelo"""
        model_info = self.detect_model_type(model_path)
        
        if not model_info:
            return {"error": "No se pudo detectar el modelo"}
        
        file_stats = os.stat(model_path)
        
        return {
            "file_path": model_info.file_path,
            "file_size_mb": round(file_stats.st_size / (1024 * 1024), 2),
            "model_type": model_info.model_type,
            "format": model_info.format,
            "framework": model_info.framework,
            "classes": model_info.classes,
            "input_shape": model_info.input_shape,
            "metadata": model_info.metadata,
            "supported": True
        }

# Función de utilidad global
def detect_model_type(model_path: str) -> Optional[ModelInfo]:
    """Función de conveniencia para detectar tipo de modelo"""
    detector = UniversalModelDetector()
    return detector.detect_model_type(model_path)

def is_supported_model(model_path: str) -> bool:
    """Verificar si un modelo es soportado"""
    detector = UniversalModelDetector()
    return detector.is_supported_format(model_path)

# Prueba rápida
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        model_path = sys.argv[1]
        detector = UniversalModelDetector()
        
        print(f"🔍 Analizando modelo: {model_path}")
        summary = detector.get_model_summary(model_path)
        
        print("\n📋 RESUMEN DEL MODELO:")
        for key, value in summary.items():
            print(f"   {key}: {value}")
    else:
        print("Uso: python model_detector.py <ruta_al_modelo>")
        print(f"Formatos soportados: {UniversalModelDetector().get_supported_formats()}")