#!/usr/bin/env python3
"""
model_adapters.py - Adaptadores específicos para cada framework
Implementan UniversalModelInterface para YOLO, TensorFlow, PyTorch, ONNX
"""
import cv2
import numpy as np
import logging
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

from .interfaces import UniversalModelInterface, Detection, ModelInfo

class YOLOAdapter(UniversalModelInterface):
    """Adaptador para modelos YOLO (Ultralytics)"""
    
    def __init__(self):
        self.model = None
        self.model_info = None
        self.logger = logging.getLogger(__name__)
        self._is_loaded = False
    
    def load_model(self, model_path: str, config: Dict[str, Any] = None) -> bool:
        """Cargar modelo YOLO"""
        try:
            from ultralytics import YOLO
            
            self.logger.info(f"📥 Cargando modelo YOLO: {model_path}")
            
            # Cargar modelo
            self.model = YOLO(model_path)
            
            # Crear información del modelo
            self.model_info = ModelInfo(
                file_path=model_path,
                model_type='yolo',
                format=Path(model_path).suffix.lstrip('.'),
                framework='ultralytics',
                classes=list(self.model.names.values()) if hasattr(self.model, 'names') else None
            )
            
            self._is_loaded = True
            self.logger.info(f"✅ Modelo YOLO cargado exitosamente")
            
            # Aplicar configuración si se proporciona
            if config:
                self._apply_config(config)
            
            return True
            
        except ImportError:
            self.logger.error("❌ Ultralytics no instalado. Instala con: pip install ultralytics")
            return False
        except Exception as e:
            self.logger.error(f"❌ Error cargando modelo YOLO: {e}")
            return False
    
    def predict(self, frame: np.ndarray, confidence_threshold: float = 0.5) -> List[Detection]:
        """Realizar predicción con YOLO"""
        if not self._is_loaded:
            return []
        
        try:
            # Realizar inferencia
            results = self.model(frame, conf=confidence_threshold, verbose=False)
            
            detections = []
            
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for i in range(len(boxes)):
                        # Extraer datos
                        box = boxes.xyxy[i].cpu().numpy()
                        conf = float(boxes.conf[i].cpu().numpy())
                        cls_id = int(boxes.cls[i].cpu().numpy())
                        
                        # Obtener nombre de clase
                        class_name = self.model.names.get(cls_id, f"class_{cls_id}")
                        
                        # Crear detección
                        detection = Detection(
                            class_name=class_name,
                            confidence=conf,
                            bbox=(int(box[0]), int(box[1]), int(box[2]), int(box[3])),
                            metadata={
                                'class_id': cls_id,
                                'model_type': 'yolo',
                                'framework': 'ultralytics'
                            }
                        )
                        
                        detections.append(detection)
            
            return detections
            
        except Exception as e:
            self.logger.error(f"❌ Error en predicción YOLO: {e}")
            return []
    
    def get_classes(self) -> List[str]:
        """Obtener clases del modelo YOLO"""
        if self._is_loaded and hasattr(self.model, 'names'):
            return list(self.model.names.values())
        return []
    
    def get_model_info(self) -> ModelInfo:
        """Obtener información del modelo"""
        return self.model_info
    
    def is_loaded(self) -> bool:
        """Verificar si está cargado"""
        return self._is_loaded
    
    def unload_model(self) -> bool:
        """Descargar modelo"""
        try:
            self.model = None
            self.model_info = None
            self._is_loaded = False
            self.logger.info("🗑️  Modelo YOLO descargado")
            return True
        except Exception as e:
            self.logger.error(f"❌ Error descargando modelo YOLO: {e}")
            return False
    
    def _apply_config(self, config: Dict[str, Any]):
        """Aplicar configuración específica de YOLO"""
        # Configuraciones que se pueden aplicar
        if 'device' in config:
            self.model.to(config['device'])

class TensorFlowAdapter(UniversalModelInterface):
    """Adaptador para modelos TensorFlow"""
    
    def __init__(self):
        self.model = None
        self.model_info = None
        self.logger = logging.getLogger(__name__)
        self._is_loaded = False
        self.input_size = (640, 640)
    
    def load_model(self, model_path: str, config: Dict[str, Any] = None) -> bool:
        """Cargar modelo TensorFlow"""
        try:
            import tensorflow as tf
            
            self.logger.info(f"📥 Cargando modelo TensorFlow: {model_path}")
            
            # Cargar según el formato
            if model_path.endswith('.h5'):
                self.model = tf.keras.models.load_model(model_path, compile=False)
            elif model_path.endswith('.pb'):
                self.model = tf.saved_model.load(model_path)
            else:
                # Intentar como SavedModel
                self.model = tf.saved_model.load(model_path)
            
            # Crear información del modelo
            self.model_info = ModelInfo(
                file_path=model_path,
                model_type='tensorflow',
                format=Path(model_path).suffix.lstrip('.'),
                framework='tensorflow'
            )
            
            self._is_loaded = True
            self.logger.info("✅ Modelo TensorFlow cargado exitosamente")
            
            return True
            
        except ImportError:
            self.logger.error("❌ TensorFlow no instalado. Instala con: pip install tensorflow")
            return False
        except Exception as e:
            self.logger.error(f"❌ Error cargando modelo TensorFlow: {e}")
            return False
    
    def predict(self, frame: np.ndarray, confidence_threshold: float = 0.5) -> List[Detection]:
        """Realizar predicción con TensorFlow"""
        if not self._is_loaded:
            return []
        
        try:
            # Preprocesar imagen
            input_tensor = self._preprocess_frame(frame)
            
            # Realizar inferencia
            if hasattr(self.model, 'predict'):
                # Modelo Keras
                predictions = self.model.predict(input_tensor, verbose=0)
            else:
                # SavedModel
                predictions = self.model(input_tensor)
            
            # Convertir predicciones a detecciones
            detections = self._parse_tensorflow_output(predictions, confidence_threshold, frame.shape)
            
            return detections
            
        except Exception as e:
            self.logger.error(f"❌ Error en predicción TensorFlow: {e}")
            return []
    
    def _preprocess_frame(self, frame: np.ndarray) -> np.ndarray:
        """Preprocesar frame para TensorFlow"""
        # Redimensionar
        resized = cv2.resize(frame, self.input_size)
        
        # Normalizar
        normalized = resized.astype(np.float32) / 255.0
        
        # Agregar dimensión batch
        input_tensor = np.expand_dims(normalized, axis=0)
        
        return input_tensor
    
    def _parse_tensorflow_output(self, predictions, confidence_threshold: float, 
                                original_shape: Tuple[int, int, int]) -> List[Detection]:
        """Parsear salida de TensorFlow a detecciones estándar"""
        detections = []
        
        # Esta implementación es genérica - necesitaría adaptarse según el modelo específico
        # Aquí asumimos un formato típico de detección de objetos
        
        try:
            # Si las predicciones son un diccionario (típico en modelos de detección)
            if isinstance(predictions, dict):
                boxes = predictions.get('detection_boxes', predictions.get('boxes'))
                scores = predictions.get('detection_scores', predictions.get('scores'))
                classes = predictions.get('detection_classes', predictions.get('classes'))
                
                if boxes is not None and scores is not None:
                    # Convertir a numpy si es necesario
                    if hasattr(boxes, 'numpy'):
                        boxes = boxes.numpy()
                        scores = scores.numpy()
                        if classes is not None:
                            classes = classes.numpy()
                    
                    h, w = original_shape[:2]
                    
                    for i in range(len(boxes[0])):  # Primer batch
                        score = scores[0][i]
                        if score >= confidence_threshold:
                            box = boxes[0][i]
                            
                            # Convertir coordenadas normalizadas a píxeles
                            y1, x1, y2, x2 = box
                            x1, x2 = int(x1 * w), int(x2 * w)
                            y1, y2 = int(y1 * h), int(y2 * h)
                            
                            class_id = int(classes[0][i]) if classes is not None else 0
                            class_name = f"class_{class_id}"
                            
                            detection = Detection(
                                class_name=class_name,
                                confidence=float(score),
                                bbox=(x1, y1, x2, y2),
                                metadata={
                                    'class_id': class_id,
                                    'model_type': 'tensorflow',
                                    'framework': 'tensorflow'
                                }
                            )
                            
                            detections.append(detection)
            
        except Exception as e:
            self.logger.warning(f"⚠️  Error parseando salida TensorFlow: {e}")
        
        return detections
    
    def get_classes(self) -> List[str]:
        """Obtener clases - requiere configuración externa"""
        # TensorFlow no siempre incluye nombres de clases en el modelo
        return []
    
    def get_model_info(self) -> ModelInfo:
        return self.model_info
    
    def is_loaded(self) -> bool:
        return self._is_loaded
    
    def unload_model(self) -> bool:
        try:
            import tensorflow as tf
            tf.keras.backend.clear_session()
            self.model = None
            self.model_info = None
            self._is_loaded = False
            self.logger.info("🗑️  Modelo TensorFlow descargado")
            return True
        except Exception as e:
            self.logger.error(f"❌ Error descargando modelo TensorFlow: {e}")
            return False

class PyTorchAdapter(UniversalModelInterface):
    """Adaptador para modelos PyTorch genéricos"""
    
    def __init__(self):
        self.model = None
        self.model_info = None
        self.logger = logging.getLogger(__name__)
        self._is_loaded = False
        self.device = 'cpu'
        self.input_size = (640, 640)
    
    def load_model(self, model_path: str, config: Dict[str, Any] = None) -> bool:
        """Cargar modelo PyTorch"""
        try:
            import torch
            
            self.logger.info(f"📥 Cargando modelo PyTorch: {model_path}")
            
            # Detectar dispositivo
            self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
            
            # Cargar modelo
            checkpoint = torch.load(model_path, map_location=self.device)
            
            # Manejar diferentes formatos de checkpoint
            if isinstance(checkpoint, dict):
                if 'model' in checkpoint:
                    self.model = checkpoint['model']
                elif 'state_dict' in checkpoint:
                    # Necesitaría arquitectura del modelo para cargar state_dict
                    self.logger.warning("⚠️  Modelo requiere arquitectura específica")
                    return False
                else:
                    self.model = checkpoint
            else:
                self.model = checkpoint
            
            # Configurar modelo para inferencia
            self.model.eval()
            if hasattr(self.model, 'to'):
                self.model.to(self.device)
            
            # Crear información del modelo
            self.model_info = ModelInfo(
                file_path=model_path,
                model_type='pytorch',
                format=Path(model_path).suffix.lstrip('.'),
                framework='torch'
            )
            
            self._is_loaded = True
            self.logger.info(f"✅ Modelo PyTorch cargado en {self.device}")
            
            return True
            
        except ImportError:
            self.logger.error("❌ PyTorch no instalado. Instala con: pip install torch")
            return False
        except Exception as e:
            self.logger.error(f"❌ Error cargando modelo PyTorch: {e}")
            return False
    
    def predict(self, frame: np.ndarray, confidence_threshold: float = 0.5) -> List[Detection]:
        """Realizar predicción con PyTorch"""
        if not self._is_loaded:
            return []
        
        try:
            import torch
            
            # Preprocesar
            input_tensor = self._preprocess_frame(frame)
            
            # Inferencia
            with torch.no_grad():
                predictions = self.model(input_tensor)
            
            # Convertir a detecciones
            detections = self._parse_pytorch_output(predictions, confidence_threshold, frame.shape)
            
            return detections
            
        except Exception as e:
            self.logger.error(f"❌ Error en predicción PyTorch: {e}")
            return []
    
    def _preprocess_frame(self, frame: np.ndarray):
        """Preprocesar frame para PyTorch"""
        import torch
        
        # Redimensionar
        resized = cv2.resize(frame, self.input_size)
        
        # Convertir BGR a RGB
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        
        # Normalizar y cambiar formato (H,W,C) -> (C,H,W)
        normalized = rgb.astype(np.float32) / 255.0
        transposed = np.transpose(normalized, (2, 0, 1))
        
        # Convertir a tensor y agregar batch dimension
        tensor = torch.from_numpy(transposed).unsqueeze(0)
        
        return tensor.to(self.device)
    
    def _parse_pytorch_output(self, predictions, confidence_threshold: float,
                            original_shape: Tuple[int, int, int]) -> List[Detection]:
        """Parsear salida de PyTorch - implementación genérica"""
        detections = []
        
        # Esta implementación es muy básica y necesitaría adaptarse 
        # según la arquitectura específica del modelo
        try:
            # Convertir a numpy
            if hasattr(predictions, 'cpu'):
                predictions = predictions.cpu().numpy()
            
            # Implementación placeholder - adaptaría según modelo específico
            self.logger.warning("⚠️  Parsing PyTorch genérico - adaptar según modelo específico")
            
        except Exception as e:
            self.logger.warning(f"⚠️  Error parseando salida PyTorch: {e}")
        
        return detections
    
    def get_classes(self) -> List[str]:
        return []
    
    def get_model_info(self) -> ModelInfo:
        return self.model_info
    
    def is_loaded(self) -> bool:
        return self._is_loaded
    
    def unload_model(self) -> bool:
        try:
            import torch
            
            if self.model is not None:
                del self.model
            
            # Limpiar caché GPU si está disponible
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            self.model = None
            self.model_info = None
            self._is_loaded = False
            self.logger.info("🗑️  Modelo PyTorch descargado")
            return True
        except Exception as e:
            self.logger.error(f"❌ Error descargando modelo PyTorch: {e}")
            return False

class ONNXAdapter(UniversalModelInterface):
    """Adaptador para modelos ONNX"""
    
    def __init__(self):
        self.session = None
        self.model_info = None
        self.logger = logging.getLogger(__name__)
        self._is_loaded = False
        self.input_name = None
        self.output_names = None
        self.input_shape = None
    
    def load_model(self, model_path: str, config: Dict[str, Any] = None) -> bool:
        """Cargar modelo ONNX"""
        try:
            import onnxruntime as ort
            
            self.logger.info(f"📥 Cargando modelo ONNX: {model_path}")
            
            # Configurar providers (GPU/CPU)
            providers = ['CPUExecutionProvider']
            if ort.get_device() == 'GPU':
                providers.insert(0, 'CUDAExecutionProvider')
            
            # Crear sesión
            self.session = ort.InferenceSession(model_path, providers=providers)
            
            # Obtener información de entrada y salida
            self.input_name = self.session.get_inputs()[0].name
            self.output_names = [output.name for output in self.session.get_outputs()]
            self.input_shape = self.session.get_inputs()[0].shape
            
            # Crear información del modelo
            self.model_info = ModelInfo(
                file_path=model_path,
                model_type='onnx',
                format='onnx',
                framework='onnxruntime',
                input_shape=tuple(self.input_shape) if self.input_shape else None
            )
            
            self._is_loaded = True
            self.logger.info(f"✅ Modelo ONNX cargado con providers: {providers}")
            
            return True
            
        except ImportError:
            self.logger.error("❌ ONNX Runtime no instalado. Instala con: pip install onnxruntime")
            return False
        except Exception as e:
            self.logger.error(f"❌ Error cargando modelo ONNX: {e}")
            return False
    
    def predict(self, frame: np.ndarray, confidence_threshold: float = 0.5) -> List[Detection]:
        """Realizar predicción con ONNX"""
        if not self._is_loaded:
            return []
        
        try:
            # Preprocesar
            input_tensor = self._preprocess_frame(frame)
            
            # Ejecutar inferencia
            outputs = self.session.run(self.output_names, {self.input_name: input_tensor})
            
            # Convertir a detecciones
            detections = self._parse_onnx_output(outputs, confidence_threshold, frame.shape)
            
            return detections
            
        except Exception as e:
            self.logger.error(f"❌ Error en predicción ONNX: {e}")
            return []
    
    def _preprocess_frame(self, frame: np.ndarray) -> np.ndarray:
        """Preprocesar frame para ONNX"""
        # Obtener tamaño de entrada dinámicamente
        if self.input_shape and len(self.input_shape) >= 3:
            # Formato típico: [batch, channels, height, width] o [batch, height, width, channels]
            if self.input_shape[1] == 3:  # CHW format
                height, width = self.input_shape[2], self.input_shape[3]
                target_format = 'CHW'
            else:  # HWC format
                height, width = self.input_shape[1], self.input_shape[2]
                target_format = 'HWC'
        else:
            height, width = 640, 640
            target_format = 'CHW'
        
        # Redimensionar
        resized = cv2.resize(frame, (width, height))
        
        # Convertir BGR a RGB
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        
        # Normalizar
        normalized = rgb.astype(np.float32) / 255.0
        
        # Ajustar formato según modelo
        if target_format == 'CHW':
            # (H,W,C) -> (C,H,W)
            processed = np.transpose(normalized, (2, 0, 1))
        else:
            processed = normalized
        
        # Agregar dimensión batch
        input_tensor = np.expand_dims(processed, axis=0)
        
        return input_tensor
    
    def _parse_onnx_output(self, outputs, confidence_threshold: float,
                          original_shape: Tuple[int, int, int]) -> List[Detection]:
        """Parsear salida de ONNX"""
        detections = []
        
        try:
            # Implementación genérica - adaptaría según modelo específico
            if len(outputs) > 0:
                predictions = outputs[0]
                
                # Formato típico YOLO: [batch, num_detections, 85] donde 85 = 4(bbox) + 1(conf) + 80(classes)
                if len(predictions.shape) == 3 and predictions.shape[2] >= 6:
                    batch_predictions = predictions[0]  # Primer batch
                    
                    h, w = original_shape[:2]
                    
                    for detection in batch_predictions:
                        # Extraer datos según formato YOLO
                        if len(detection) >= 6:
                            x_center, y_center, width, height, objectness = detection[:5]
                            class_scores = detection[5:]
                            
                            # Encontrar clase con mayor probabilidad
                            max_class_score = np.max(class_scores)
                            class_id = np.argmax(class_scores)
                            
                            # Calcular confianza final
                            confidence = objectness * max_class_score
                            
                            if confidence >= confidence_threshold:
                                # Convertir coordenadas del centro a esquinas
                                x1 = int((x_center - width/2) * w)
                                y1 = int((y_center - height/2) * h)
                                x2 = int((x_center + width/2) * w)
                                y2 = int((y_center + height/2) * h)
                                
                                detection_obj = Detection(
                                    class_name=f"class_{class_id}",
                                    confidence=float(confidence),
                                    bbox=(x1, y1, x2, y2),
                                    metadata={
                                        'class_id': int(class_id),
                                        'objectness': float(objectness),
                                        'model_type': 'onnx',
                                        'framework': 'onnxruntime'
                                    }
                                )
                                
                                detections.append(detection_obj)
        
        except Exception as e:
            self.logger.warning(f"⚠️  Error parseando salida ONNX: {e}")
        
        return detections
    
    def get_classes(self) -> List[str]:
        return []
    
    def get_model_info(self) -> ModelInfo:
        return self.model_info
    
    def is_loaded(self) -> bool:
        return self._is_loaded
    
    def unload_model(self) -> bool:
        try:
            if self.session:
                del self.session
            
            self.session = None
            self.model_info = None
            self._is_loaded = False
            self.input_name = None
            self.output_names = None
            self.input_shape = None
            
            self.logger.info("🗑️  Modelo ONNX descargado")
            return True
        except Exception as e:
            self.logger.error(f"❌ Error descargando modelo ONNX: {e}")
            return False

# Factory para crear adaptadores
class ModelAdapterFactory:
    """Factory para crear adaptadores según tipo de modelo"""
    
    @staticmethod
    def create_adapter(model_type: str) -> Optional[UniversalModelInterface]:
        """
        Crear adaptador según tipo de modelo
        
        Args:
            model_type: Tipo de modelo ('yolo', 'tensorflow', 'pytorch', 'onnx')
            
        Returns:
            Adaptador correspondiente o None si no se soporta
        """
        adapters = {
            'yolo': YOLOAdapter,
            'tensorflow': TensorFlowAdapter,
            'pytorch': PyTorchAdapter,
            'onnx': ONNXAdapter
        }
        
        adapter_class = adapters.get(model_type.lower())
        if adapter_class:
            return adapter_class()
        
        return None
    
    @staticmethod
    def get_supported_types() -> List[str]:
        """Obtener tipos de modelos soportados"""
        return ['yolo', 'tensorflow', 'pytorch', 'onnx']

# Función de conveniencia
def create_adapter(model_type: str) -> Optional[UniversalModelInterface]:
    """Crear adaptador usando factory"""
    return ModelAdapterFactory.create_adapter(model_type)