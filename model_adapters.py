#!/usr/bin/env python3
"""
model_adapters.py - Adaptadores específicos para cada tipo de modelo de IA
Implementaciones concretas de UniversalModelInterface para cada framework
"""
import os
import logging
import numpy as np
from typing import List, Optional, Dict, Any, Tuple
from pathlib import Path

from interfaces import (
    UniversalModelInterface, ModelType, ModelInfo, Detection,
    ModelLoadError, InferenceError, validate_image, normalize_bbox
)

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class YOLOAdapter(UniversalModelInterface):
    """Adaptador para modelos YOLO (Ultralytics)"""
    
    def __init__(self):
        self.model = None
        self.model_info = None
        self._model_type = ModelType.YOLO
    
    @property
    def model_type(self) -> ModelType:
        return self._model_type
    
    def load_model(self, model_path: str, **kwargs) -> bool:
        """Cargar modelo YOLO"""
        try:
            # Verificar si ultralytics está disponible
            try:
                from ultralytics import YOLO
            except ImportError:
                raise ModelLoadError("ultralytics no está instalado. Instalar con: pip install ultralytics")
            
            logger.info(f"🎯 Cargando modelo YOLO: {Path(model_path).name}")
            
            # Cargar modelo
            self.model = YOLO(model_path)
            
            # Obtener información del modelo
            self._extract_model_info(model_path, **kwargs)
            
            logger.info(f"✅ Modelo YOLO cargado exitosamente")
            logger.info(f"   📊 Clases: {len(self.model_info.classes)}")
            logger.info(f"   🎯 Input size: {self.model_info.input_size}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error cargando modelo YOLO: {e}")
            self.model = None
            self.model_info = None
            raise ModelLoadError(f"Error cargando YOLO: {e}")
    
    def _extract_model_info(self, model_path: str, **kwargs):
        """Extraer información del modelo YOLO"""
        try:
            # Información básica
            img_size = kwargs.get('imgsz', 640)
            if isinstance(img_size, int):
                input_size = (img_size, img_size)
            else:
                input_size = tuple(img_size[:2])
            
            # Nombres de clases
            if hasattr(self.model, 'names'):
                class_names = list(self.model.names.values())
            else:
                class_names = [f"class_{i}" for i in range(80)]  # COCO por defecto
            
            self.model_info = ModelInfo(
                path=model_path,
                model_type=self.model_type,
                input_size=input_size,
                classes=class_names,
                confidence_threshold=kwargs.get('conf', 0.5),
                nms_threshold=kwargs.get('iou', 0.4),
                metadata={
                    'framework': 'ultralytics',
                    'device': kwargs.get('device', 'auto'),
                    'half': kwargs.get('half', False)
                }
            )
            
        except Exception as e:
            logger.warning(f"⚠️  Error extrayendo info del modelo YOLO: {e}")
            # Información por defecto
            self.model_info = ModelInfo(
                path=model_path,
                model_type=self.model_type,
                input_size=(640, 640),
                classes=[f"class_{i}" for i in range(80)],
                confidence_threshold=0.5,
                nms_threshold=0.4
            )
    
    def predict(self, image: np.ndarray, **kwargs) -> List[Detection]:
        """Realizar predicción con YOLO"""
        if not self.is_loaded():
            raise InferenceError("Modelo YOLO no está cargado")
        
        if not validate_image(image):
            raise InferenceError("Imagen inválida para YOLO")
        
        try:
            # Parámetros de inferencia
            conf = kwargs.get('conf', self.model_info.confidence_threshold)
            iou = kwargs.get('iou', self.model_info.nms_threshold)
            
            # Realizar predicción
            results = self.model(image, conf=conf, iou=iou, verbose=False)
            
            detections = []
            for result in results:
                if result.boxes is not None:
                    boxes = result.boxes
                    
                    for i in range(len(boxes)):
                        # Extraer datos
                        bbox = boxes.xyxy[i].cpu().numpy().astype(int)
                        confidence = float(boxes.conf[i].cpu().numpy())
                        class_id = int(boxes.cls[i].cpu().numpy())
                        
                        # Nombre de clase
                        class_name = self.model_info.classes[class_id] if class_id < len(self.model_info.classes) else f"class_{class_id}"
                        
                        # Normalizar bbox
                        bbox = normalize_bbox(tuple(bbox), image.shape[1], image.shape[0])
                        
                        # Crear detección
                        detection = Detection(
                            class_name=class_name,
                            confidence=confidence,
                            bbox=bbox,
                            metadata={
                                'class_id': class_id,
                                'model_type': 'yolo',
                                'framework': 'ultralytics'
                            }
                        )
                        
                        detections.append(detection)
            
            logger.debug(f"🎯 YOLO detectó {len(detections)} objetos")
            return detections
            
        except Exception as e:
            logger.error(f"❌ Error en predicción YOLO: {e}")
            raise InferenceError(f"Error en predicción YOLO: {e}")
    
    def get_model_info(self) -> Optional[ModelInfo]:
        """Obtener información del modelo YOLO"""
        return self.model_info
    
    def is_loaded(self) -> bool:
        """Verificar si el modelo YOLO está cargado"""
        return self.model is not None and self.model_info is not None
    
    def unload_model(self) -> bool:
        """Descargar modelo YOLO"""
        try:
            if self.model is not None:
                del self.model
                self.model = None
            self.model_info = None
            logger.info("✅ Modelo YOLO descargado")
            return True
        except Exception as e:
            logger.error(f"❌ Error descargando modelo YOLO: {e}")
            return False
    
    def get_supported_formats(self) -> List[str]:
        """Formatos soportados por YOLO"""
        return ['.pt', '.onnx', '.torchscript', '.pb', '.tflite', '.edgetpu', '.engine', '.ncnn']


class TensorFlowAdapter(UniversalModelInterface):
    """Adaptador para modelos TensorFlow"""
    
    def __init__(self):
        self.model = None
        self.model_info = None
        self._model_type = ModelType.TENSORFLOW
        self.session = None
    
    @property
    def model_type(self) -> ModelType:
        return self._model_type
    
    def load_model(self, model_path: str, **kwargs) -> bool:
        """Cargar modelo TensorFlow"""
        try:
            # Verificar TensorFlow
            try:
                import tensorflow as tf
            except ImportError:
                raise ModelLoadError("tensorflow no está instalado. Instalar con: pip install tensorflow")
            
            logger.info(f"🧠 Cargando modelo TensorFlow: {Path(model_path).name}")
            
            # Detectar tipo de modelo TensorFlow
            if model_path.endswith('.tflite'):
                self._load_tflite_model(model_path, **kwargs)
            elif model_path.endswith(('.pb', '.pbtxt')):
                self._load_frozen_model(model_path, **kwargs)
            elif model_path.endswith(('.h5', '.keras')):
                self._load_keras_model(model_path, **kwargs)
            elif os.path.isdir(model_path) and os.path.exists(os.path.join(model_path, 'saved_model.pb')):
                self._load_saved_model(model_path, **kwargs)
            else:
                raise ModelLoadError(f"Formato de TensorFlow no soportado: {model_path}")
            
            logger.info(f"✅ Modelo TensorFlow cargado exitosamente")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error cargando modelo TensorFlow: {e}")
            self.model = None
            self.model_info = None
            raise ModelLoadError(f"Error cargando TensorFlow: {e}")
    
    def _load_saved_model(self, model_path: str, **kwargs):
        """Cargar SavedModel de TensorFlow"""
        import tensorflow as tf
        
        self.model = tf.saved_model.load(model_path)
        
        # Información básica
        input_size = kwargs.get('input_size', (640, 640))
        classes = kwargs.get('classes', [f"class_{i}" for i in range(80)])
        
        self.model_info = ModelInfo(
            path=model_path,
            model_type=self.model_type,
            input_size=input_size,
            classes=classes,
            confidence_threshold=kwargs.get('conf', 0.5),
            nms_threshold=kwargs.get('iou', 0.4),
            metadata={'format': 'saved_model', 'framework': 'tensorflow'}
        )
    
    def _load_tflite_model(self, model_path: str, **kwargs):
        """Cargar modelo TensorFlow Lite"""
        import tensorflow as tf
        
        self.model = tf.lite.Interpreter(model_path=model_path)
        self.model.allocate_tensors()
        
        # Obtener información de input
        input_details = self.model.get_input_details()
        input_shape = input_details[0]['shape']
        
        if len(input_shape) == 4:  # [batch, height, width, channels]
            input_size = (input_shape[2], input_shape[1])
        else:
            input_size = kwargs.get('input_size', (640, 640))
        
        classes = kwargs.get('classes', [f"class_{i}" for i in range(80)])
        
        self.model_info = ModelInfo(
            path=model_path,
            model_type=self.model_type,
            input_size=input_size,
            classes=classes,
            confidence_threshold=kwargs.get('conf', 0.5),
            nms_threshold=kwargs.get('iou', 0.4),
            metadata={'format': 'tflite', 'framework': 'tensorflow'}
        )
    
    def _load_keras_model(self, model_path: str, **kwargs):
        """Cargar modelo Keras"""
        import tensorflow as tf
        
        self.model = tf.keras.models.load_model(model_path)
        
        # Información del modelo
        input_shape = self.model.input_shape
        if len(input_shape) == 4:  # [batch, height, width, channels]
            input_size = (input_shape[2], input_shape[1])
        else:
            input_size = kwargs.get('input_size', (640, 640))
        
        classes = kwargs.get('classes', [f"class_{i}" for i in range(80)])
        
        self.model_info = ModelInfo(
            path=model_path,
            model_type=self.model_type,
            input_size=input_size,
            classes=classes,
            confidence_threshold=kwargs.get('conf', 0.5),
            nms_threshold=kwargs.get('iou', 0.4),
            metadata={'format': 'keras', 'framework': 'tensorflow'}
        )
    
    def _load_frozen_model(self, model_path: str, **kwargs):
        """Cargar modelo frozen (.pb)"""
        import tensorflow as tf
        
        # Para TensorFlow 2.x, usar tf.compat.v1
        if hasattr(tf, 'compat'):
            tf = tf.compat.v1
            tf.disable_v2_behavior()
        
        with tf.gfile.GFile(model_path, "rb") as f:
            graph_def = tf.GraphDef()
            graph_def.ParseFromString(f.read())
        
        self.model = graph_def
        
        input_size = kwargs.get('input_size', (640, 640))
        classes = kwargs.get('classes', [f"class_{i}" for i in range(80)])
        
        self.model_info = ModelInfo(
            path=model_path,
            model_type=self.model_type,
            input_size=input_size,
            classes=classes,
            confidence_threshold=kwargs.get('conf', 0.5),
            nms_threshold=kwargs.get('iou', 0.4),
            metadata={'format': 'frozen', 'framework': 'tensorflow'}
        )
    
    def predict(self, image: np.ndarray, **kwargs) -> List[Detection]:
        """Realizar predicción con TensorFlow"""
        if not self.is_loaded():
            raise InferenceError("Modelo TensorFlow no está cargado")
        
        if not validate_image(image):
            raise InferenceError("Imagen inválida para TensorFlow")
        
        try:
            format_type = self.model_info.metadata.get('format', 'unknown')
            
            if format_type == 'tflite':
                return self._predict_tflite(image, **kwargs)
            elif format_type == 'keras':
                return self._predict_keras(image, **kwargs)
            elif format_type == 'saved_model':
                return self._predict_saved_model(image, **kwargs)
            else:
                raise InferenceError(f"Predicción no implementada para formato: {format_type}")
            
        except Exception as e:
            logger.error(f"❌ Error en predicción TensorFlow: {e}")
            raise InferenceError(f"Error en predicción TensorFlow: {e}")
    
    def _predict_tflite(self, image: np.ndarray, **kwargs) -> List[Detection]:
        """Predicción con TensorFlow Lite"""
        # Preprocesar imagen
        input_details = self.model.get_input_details()
        output_details = self.model.get_output_details()
        
        input_shape = input_details[0]['shape']
        input_data = self._preprocess_image_tflite(image, input_shape)
        
        # Inferencia
        self.model.set_tensor(input_details[0]['index'], input_data)
        self.model.invoke()
        
        # Obtener resultados
        output_data = self.model.get_tensor(output_details[0]['index'])
        
        # Postprocesar (implementación básica)
        return self._postprocess_tflite_output(output_data, image.shape, **kwargs)
    
    def _predict_keras(self, image: np.ndarray, **kwargs) -> List[Detection]:
        """Predicción con Keras"""
        # Preprocesar imagen
        input_data = self._preprocess_image_keras(image)
        
        # Inferencia
        predictions = self.model.predict(input_data)
        
        # Postprocesar
        return self._postprocess_keras_output(predictions, image.shape, **kwargs)
    
    def _predict_saved_model(self, image: np.ndarray, **kwargs) -> List[Detection]:
        """Predicción con SavedModel"""
        import tensorflow as tf
        
        # Preprocesar imagen
        input_data = self._preprocess_image_saved_model(image)
        
        # Inferencia
        infer = self.model.signatures["serving_default"]
        predictions = infer(tf.constant(input_data))
        
        # Postprocesar
        return self._postprocess_saved_model_output(predictions, image.shape, **kwargs)
    
    def _preprocess_image_tflite(self, image: np.ndarray, input_shape) -> np.ndarray:
        """Preprocesar imagen para TFLite"""
        import cv2
        
        height, width = input_shape[1], input_shape[2]
        
        # Redimensionar
        resized = cv2.resize(image, (width, height))
        
        # Normalizar
        if input_shape[3] == 3:  # RGB
            resized = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        
        # Expandir dimensiones para batch
        input_data = np.expand_dims(resized, axis=0).astype(np.float32)
        
        # Normalizar a [0, 1]
        input_data = input_data / 255.0
        
        return input_data
    
    def _preprocess_image_keras(self, image: np.ndarray) -> np.ndarray:
        """Preprocesar imagen para Keras"""
        import cv2
        
        target_size = self.model_info.input_size
        
        # Redimensionar
        resized = cv2.resize(image, target_size)
        
        # Normalizar y expandir dimensiones
        input_data = np.expand_dims(resized, axis=0).astype(np.float32) / 255.0
        
        return input_data
    
    def _preprocess_image_saved_model(self, image: np.ndarray) -> np.ndarray:
        """Preprocesar imagen para SavedModel"""
        import cv2
        
        target_size = self.model_info.input_size
        
        # Redimensionar
        resized = cv2.resize(image, target_size)
        
        # Convertir a RGB
        resized = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        
        # Normalizar y expandir dimensiones
        input_data = np.expand_dims(resized, axis=0).astype(np.float32) / 255.0
        
        return input_data
    
    def _postprocess_tflite_output(self, output_data: np.ndarray, 
                                  original_shape: tuple, **kwargs) -> List[Detection]:
        """Postprocesar salida de TFLite (implementación básica)"""
        detections = []
        
        # Esta es una implementación básica - debería adaptarse según el modelo específico
        conf_threshold = kwargs.get('conf', self.model_info.confidence_threshold)
        
        # Asumiendo formato [batch, num_detections, 6] donde 6 = [x1, y1, x2, y2, conf, class_id]
        if len(output_data.shape) == 3:
            for detection in output_data[0]:  # Primer batch
                if len(detection) >= 6:
                    x1, y1, x2, y2, confidence, class_id = detection[:6]
                    
                    if confidence >= conf_threshold:
                        # Escalar coordenadas a imagen original
                        h, w = original_shape[:2]
                        bbox = (int(x1 * w), int(y1 * h), int(x2 * w), int(y2 * h))
                        bbox = normalize_bbox(bbox, w, h)
                        
                        class_name = self.model_info.classes[int(class_id)] if int(class_id) < len(self.model_info.classes) else f"class_{int(class_id)}"
                        
                        det = Detection(
                            class_name=class_name,
                            confidence=float(confidence),
                            bbox=bbox,
                            metadata={'class_id': int(class_id), 'model_type': 'tensorflow'}
                        )
                        detections.append(det)
        
        return detections
    
    def _postprocess_keras_output(self, predictions, original_shape: tuple, **kwargs) -> List[Detection]:
        """Postprocesar salida de Keras"""
        # Implementación básica - debe adaptarse según arquitectura específica
        return []
    
    def _postprocess_saved_model_output(self, predictions, original_shape: tuple, **kwargs) -> List[Detection]:
        """Postprocesar salida de SavedModel"""
        # Implementación básica - debe adaptarse según arquitectura específica
        return []
    
    def get_model_info(self) -> Optional[ModelInfo]:
        """Obtener información del modelo TensorFlow"""
        return self.model_info
    
    def is_loaded(self) -> bool:
        """Verificar si el modelo TensorFlow está cargado"""
        return self.model is not None and self.model_info is not None
    
    def unload_model(self) -> bool:
        """Descargar modelo TensorFlow"""
        try:
            if self.model is not None:
                del self.model
                self.model = None
            if self.session is not None:
                self.session.close()
                self.session = None
            self.model_info = None
            logger.info("✅ Modelo TensorFlow descargado")
            return True
        except Exception as e:
            logger.error(f"❌ Error descargando modelo TensorFlow: {e}")
            return False
    
    def get_supported_formats(self) -> List[str]:
        """Formatos soportados por TensorFlow"""
        return ['.pb', '.tflite', '.h5', '.keras', '.ckpt']


class PyTorchAdapter(UniversalModelInterface):
    """Adaptador para modelos PyTorch"""
    
    def __init__(self):
        self.model = None
        self.model_info = None
        self._model_type = ModelType.PYTORCH
        self.device = None
    
    @property
    def model_type(self) -> ModelType:
        return self._model_type
    
    def load_model(self, model_path: str, **kwargs) -> bool:
        """Cargar modelo PyTorch"""
        try:
            # Verificar PyTorch
            try:
                import torch
            except ImportError:
                raise ModelLoadError("torch no está instalado. Instalar con: pip install torch")
            
            logger.info(f"🔥 Cargando modelo PyTorch: {Path(model_path).name}")
            
            # Configurar device
            self.device = torch.device(kwargs.get('device', 'cpu'))
            
            # Cargar modelo
            checkpoint = torch.load(model_path, map_location=self.device)
            
            # El modelo puede estar en diferentes formatos
            if isinstance(checkpoint, dict):
                if 'model' in checkpoint:
                    self.model = checkpoint['model']
                elif 'state_dict' in checkpoint:
                    # Necesitaríamos la arquitectura del modelo aquí
                    raise ModelLoadError("Modelo PyTorch requiere definición de arquitectura para state_dict")
                else:
                    # Asumir que es un state_dict directo
                    raise ModelLoadError("Formato de checkpoint PyTorch no reconocido")
            else:
                # Modelo completo
                self.model = checkpoint
            
            self.model.to(self.device)
            self.model.eval()
            
            # Extraer información
            self._extract_pytorch_model_info(model_path, checkpoint, **kwargs)
            
            logger.info(f"✅ Modelo PyTorch cargado exitosamente")
            logger.info(f"   🎯 Device: {self.device}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error cargando modelo PyTorch: {e}")
            self.model = None
            self.model_info = None
            raise ModelLoadError(f"Error cargando PyTorch: {e}")
    
    def _extract_pytorch_model_info(self, model_path: str, checkpoint, **kwargs):
        """Extraer información del modelo PyTorch"""
        try:
            input_size = kwargs.get('input_size', (640, 640))
            classes = kwargs.get('classes', [f"class_{i}" for i in range(80)])
            
            # Intentar extraer clases del checkpoint
            if isinstance(checkpoint, dict) and 'names' in checkpoint:
                classes = list(checkpoint['names'].values())
            
            self.model_info = ModelInfo(
                path=model_path,
                model_type=self.model_type,
                input_size=input_size,
                classes=classes,
                confidence_threshold=kwargs.get('conf', 0.5),
                nms_threshold=kwargs.get('iou', 0.4),
                metadata={
                    'framework': 'pytorch',
                    'device': str(self.device),
                    'half': kwargs.get('half', False)
                }
            )
            
        except Exception as e:
            logger.warning(f"⚠️  Error extrayendo info del modelo PyTorch: {e}")
            self.model_info = ModelInfo(
                path=model_path,
                model_type=self.model_type,
                input_size=(640, 640),
                classes=[f"class_{i}" for i in range(80)],
                confidence_threshold=0.5,
                nms_threshold=0.4
            )
    
    def predict(self, image: np.ndarray, **kwargs) -> List[Detection]:
        """Realizar predicción con PyTorch"""
        if not self.is_loaded():
            raise InferenceError("Modelo PyTorch no está cargado")
        
        if not validate_image(image):
            raise InferenceError("Imagen inválida para PyTorch")
        
        try:
            import torch
            import cv2
            
            # Preprocesar imagen
            input_tensor = self._preprocess_image_pytorch(image)
            
            # Inferencia
            with torch.no_grad():
                predictions = self.model(input_tensor)
            
            # Postprocesar
            detections = self._postprocess_pytorch_output(predictions, image.shape, **kwargs)
            
            logger.debug(f"🔥 PyTorch detectó {len(detections)} objetos")
            return detections
            
        except Exception as e:
            logger.error(f"❌ Error en predicción PyTorch: {e}")
            raise InferenceError(f"Error en predicción PyTorch: {e}")
    
    def _preprocess_image_pytorch(self, image: np.ndarray):
        """Preprocesar imagen para PyTorch"""
        import torch
        import cv2
        
        # Redimensionar
        target_size = self.model_info.input_size
        resized = cv2.resize(image, target_size)
        
        # Convertir BGR a RGB
        rgb_image = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        
        # Normalizar a [0, 1]
        normalized = rgb_image.astype(np.float32) / 255.0
        
        # Cambiar formato de HWC a CHW
        transposed = np.transpose(normalized, (2, 0, 1))
        
        # Convertir a tensor y añadir dimensión de batch
        tensor = torch.from_numpy(transposed).unsqueeze(0).to(self.device)
        
        return tensor
    
    def _postprocess_pytorch_output(self, predictions, original_shape: tuple, **kwargs) -> List[Detection]:
        """Postprocesar salida de PyTorch"""
        detections = []
        
        # Esta es una implementación básica - debe adaptarse según la arquitectura específica
        conf_threshold = kwargs.get('conf', self.model_info.confidence_threshold)
        
        # Asumir formato típico de detección por objetos
        if isinstance(predictions, (list, tuple)):
            predictions = predictions[0]  # Primer elemento
        
        # Convertir a numpy si es tensor
        if hasattr(predictions, 'cpu'):
            predictions = predictions.cpu().numpy()
        
        # Postprocesado básico - esto debe adaptarse según el modelo específico
        # Formato asumido: [batch, num_detections, 6] donde 6 = [x1, y1, x2, y2, conf, class_id]
        if len(predictions.shape) == 3:
            for detection in predictions[0]:  # Primer batch
                if len(detection) >= 6:
                    x1, y1, x2, y2, confidence, class_id = detection[:6]
                    
                    if confidence >= conf_threshold:
                        # Escalar coordenadas a imagen original
                        h, w = original_shape[:2]
                        bbox = (int(x1 * w), int(y1 * h), int(x2 * w), int(y2 * h))
                        bbox = normalize_bbox(bbox, w, h)
                        
                        class_name = self.model_info.classes[int(class_id)] if int(class_id) < len(self.model_info.classes) else f"class_{int(class_id)}"
                        
                        det = Detection(
                            class_name=class_name,
                            confidence=float(confidence),
                            bbox=bbox,
                            metadata={'class_id': int(class_id), 'model_type': 'pytorch'}
                        )
                        detections.append(det)
        
        return detections
    
    def get_model_info(self) -> Optional[ModelInfo]:
        """Obtener información del modelo PyTorch"""
        return self.model_info
    
    def is_loaded(self) -> bool:
        """Verificar si el modelo PyTorch está cargado"""
        return self.model is not None and self.model_info is not None
    
    def unload_model(self) -> bool:
        """Descargar modelo PyTorch"""
        try:
            if self.model is not None:
                del self.model
                self.model = None
            self.model_info = None
            logger.info("✅ Modelo PyTorch descargado")
            return True
        except Exception as e:
            logger.error(f"❌ Error descargando modelo PyTorch: {e}")
            return False
    
    def get_supported_formats(self) -> List[str]:
        """Formatos soportados por PyTorch"""
        return ['.pt', '.pth', '.pkl', '.torchscript']


class ONNXAdapter(UniversalModelInterface):
    """Adaptador para modelos ONNX"""
    
    def __init__(self):
        self.session = None
        self.model_info = None
        self._model_type = ModelType.ONNX
        self.input_name = None
        self.output_names = None
    
    @property
    def model_type(self) -> ModelType:
        return self._model_type
    
    def load_model(self, model_path: str, **kwargs) -> bool:
        """Cargar modelo ONNX"""
        try:
            # Verificar ONNX Runtime
            try:
                import onnxruntime as ort
            except ImportError:
                raise ModelLoadError("onnxruntime no está instalado. Instalar con: pip install onnxruntime")
            
            logger.info(f"⚡ Cargando modelo ONNX: {Path(model_path).name}")
            
            # Configurar providers
            providers = kwargs.get('providers', ['CPUExecutionProvider'])
            
            # Crear sesión
            self.session = ort.InferenceSession(model_path, providers=providers)
            
            # Obtener información de inputs/outputs
            self.input_name = self.session.get_inputs()[0].name
            self.output_names = [output.name for output in self.session.get_outputs()]
            
            # Extraer información del modelo
            self._extract_onnx_model_info(model_path, **kwargs)
            
            logger.info(f"✅ Modelo ONNX cargado exitosamente")
            logger.info(f"   📊 Input: {self.input_name}")
            logger.info(f"   📊 Outputs: {len(self.output_names)}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error cargando modelo ONNX: {e}")
            self.session = None
            self.model_info = None
            raise ModelLoadError(f"Error cargando ONNX: {e}")
    
    def _extract_onnx_model_info(self, model_path: str, **kwargs):
        """Extraer información del modelo ONNX"""
        try:
            # Obtener shape de input
            input_shape = self.session.get_inputs()[0].shape
            
            if len(input_shape) >= 4:  # [batch, channels, height, width] o similar
                # Intentar extraer height y width
                if isinstance(input_shape[2], int) and isinstance(input_shape[3], int):
                    input_size = (input_shape[3], input_shape[2])  # (width, height)
                else:
                    input_size = kwargs.get('input_size', (640, 640))
            else:
                input_size = kwargs.get('input_size', (640, 640))
            
            classes = kwargs.get('classes', [f"class_{i}" for i in range(80)])
            
            self.model_info = ModelInfo(
                path=model_path,
                model_type=self.model_type,
                input_size=input_size,
                classes=classes,
                confidence_threshold=kwargs.get('conf', 0.5),
                nms_threshold=kwargs.get('iou', 0.4),
                metadata={
                    'framework': 'onnx',
                    'input_name': self.input_name,
                    'output_names': self.output_names,
                    'providers': [provider.name for provider in self.session.get_providers()]
                }
            )
            
        except Exception as e:
            logger.warning(f"⚠️  Error extrayendo info del modelo ONNX: {e}")
            self.model_info = ModelInfo(
                path=model_path,
                model_type=self.model_type,
                input_size=(640, 640),
                classes=[f"class_{i}" for i in range(80)],
                confidence_threshold=0.5,
                nms_threshold=0.4
            )
    
    def predict(self, image: np.ndarray, **kwargs) -> List[Detection]:
        """Realizar predicción con ONNX"""
        if not self.is_loaded():
            raise InferenceError("Modelo ONNX no está cargado")
        
        if not validate_image(image):
            raise InferenceError("Imagen inválida para ONNX")
        
        try:
            # Preprocesar imagen
            input_data = self._preprocess_image_onnx(image)
            
            # Inferencia
            outputs = self.session.run(self.output_names, {self.input_name: input_data})
            
            # Postprocesar
            detections = self._postprocess_onnx_output(outputs, image.shape, **kwargs)
            
            logger.debug(f"⚡ ONNX detectó {len(detections)} objetos")
            return detections
            
        except Exception as e:
            logger.error(f"❌ Error en predicción ONNX: {e}")
            raise InferenceError(f"Error en predicción ONNX: {e}")
    
    def _preprocess_image_onnx(self, image: np.ndarray) -> np.ndarray:
        """Preprocesar imagen para ONNX"""
        import cv2
        
        # Redimensionar
        target_size = self.model_info.input_size
        resized = cv2.resize(image, target_size)
        
        # Convertir BGR a RGB
        rgb_image = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        
        # Normalizar a [0, 1]
        normalized = rgb_image.astype(np.float32) / 255.0
        
        # Cambiar formato de HWC a CHW
        transposed = np.transpose(normalized, (2, 0, 1))
        
        # Añadir dimensión de batch
        input_data = np.expand_dims(transposed, axis=0)
        
        return input_data
    
    def _postprocess_onnx_output(self, outputs: list, original_shape: tuple, **kwargs) -> List[Detection]:
            """Postprocesar salida de ONNX"""
            detections = []
            
            # Esta es una implementación básica - debe adaptarse según el modelo específico
            conf_threshold = kwargs.get('conf', self.model_info.confidence_threshold)
            
            # Tomar la primera salida (típicamente las detecciones)
            output_data = outputs[0]
            
            # Formato típico: [batch, num_detections, 6] donde 6 = [x1, y1, x2, y2, conf, class_id]
            if len(output_data.shape) == 3:
                for detection in output_data[0]:  # Primer batch
                    if len(detection) >= 6:
                        x1, y1, x2, y2, confidence, class_id = detection[:6]
                        
                        if confidence >= conf_threshold:
                            # Escalar coordenadas a imagen original
                            h, w = original_shape[:2]
                            bbox = (int(x1 * w), int(y1 * h), int(x2 * w), int(y2 * h))
                            bbox = normalize_bbox(bbox, w, h)
                            
                            class_name = self.model_info.classes[int(class_id)] if int(class_id) < len(self.model_info.classes) else f"class_{int(class_id)}"
                            
                            det = Detection(
                                class_name=class_name,
                                confidence=float(confidence),
                                bbox=bbox,
                                metadata={'class_id': int(class_id), 'model_type': 'onnx'}
                            )
                            detections.append(det)
            
            return detections
        
            def get_model_info(self) -> Optional[ModelInfo]:
                """Obtener información del modelo ONNX"""
                return self.model_info
            
            def is_loaded(self) -> bool:
                """Verificar si el modelo ONNX está cargado"""
                return self.session is not None and self.model_info is not None
            
            def unload_model(self) -> bool:
                """Descargar modelo ONNX"""
                try:
                    if self.session is not None:
                        del self.session
                        self.session = None
                    self.model_info = None
                    self.input_name = None
                    self.output_names = None
                    logger.info("✅ Modelo ONNX descargado")
                    return True
                except Exception as e:
                    logger.error(f"❌ Error descargando modelo ONNX: {e}")
                    return False
            
            def get_supported_formats(self) -> List[str]:
                """Formatos soportados por ONNX"""
                return ['.onnx']


    class OpenVINOAdapter(UniversalModelInterface):
        """Adaptador para modelos OpenVINO"""
        
        def __init__(self):
            self.compiled_model = None
            self.model_info = None
            self._model_type = ModelType.OPENVINO
            self.input_layer = None
            self.output_layer = None
        
        @property
        def model_type(self) -> ModelType:
            return self._model_type
        
        def load_model(self, model_path: str, **kwargs) -> bool:
            """Cargar modelo OpenVINO"""
            try:
                # Verificar OpenVINO
                try:
                    from openvino import Core
                except ImportError:
                    raise ModelLoadError("openvino no está instalado. Instalar con: pip install openvino")
                
                logger.info(f"🚀 Cargando modelo OpenVINO: {Path(model_path).name}")
                
                # Crear core y cargar modelo
                ie = Core()
                model = ie.read_model(model_path)
                
                # Compilar modelo
                device = kwargs.get('device', 'CPU')
                self.compiled_model = ie.compile_model(model, device)
                
                # Obtener información de layers
                self.input_layer = self.compiled_model.input(0)
                self.output_layer = self.compiled_model.output(0)
                
                # Extraer información del modelo
                self._extract_openvino_model_info(model_path, **kwargs)
                
                logger.info(f"✅ Modelo OpenVINO cargado exitosamente")
                logger.info(f"   🎯 Device: {device}")
                
                return True
                
            except Exception as e:
                logger.error(f"❌ Error cargando modelo OpenVINO: {e}")
                self.compiled_model = None
                self.model_info = None
                raise ModelLoadError(f"Error cargando OpenVINO: {e}")
        
        def _extract_openvino_model_info(self, model_path: str, **kwargs):
            """Extraer información del modelo OpenVINO"""
            try:
                # Obtener shape de input
                input_shape = self.input_layer.shape
                
                if len(input_shape) >= 4:  # [batch, channels, height, width]
                    input_size = (input_shape[3], input_shape[2])  # (width, height)
                else:
                    input_size = kwargs.get('input_size', (640, 640))
                
                classes = kwargs.get('classes', [f"class_{i}" for i in range(80)])
                
                self.model_info = ModelInfo(
                    path=model_path,
                    model_type=self.model_type,
                    input_size=input_size,
                    classes=classes,
                    confidence_threshold=kwargs.get('conf', 0.5),
                    nms_threshold=kwargs.get('iou', 0.4),
                    metadata={
                        'framework': 'openvino',
                        'input_shape': list(input_shape),
                        'output_shape': list(self.output_layer.shape)
                    }
                )
                
            except Exception as e:
                logger.warning(f"⚠️  Error extrayendo info del modelo OpenVINO: {e}")
                self.model_info = ModelInfo(
                    path=model_path,
                    model_type=self.model_type,
                    input_size=(640, 640),
                    classes=[f"class_{i}" for i in range(80)],
                    confidence_threshold=0.5,
                    nms_threshold=0.4
                )
        
        def predict(self, image: np.ndarray, **kwargs) -> List[Detection]:
            """Realizar predicción con OpenVINO"""
            if not self.is_loaded():
                raise InferenceError("Modelo OpenVINO no está cargado")
            
            if not validate_image(image):
                raise InferenceError("Imagen inválida para OpenVINO")
            
            try:
                # Preprocesar imagen
                input_data = self._preprocess_image_openvino(image)
                
                # Inferencia
                result = self.compiled_model([input_data])[self.output_layer]
                
                # Postprocesar
                detections = self._postprocess_openvino_output(result, image.shape, **kwargs)
                
                logger.debug(f"🚀 OpenVINO detectó {len(detections)} objetos")
                return detections
                
            except Exception as e:
                logger.error(f"❌ Error en predicción OpenVINO: {e}")
                raise InferenceError(f"Error en predicción OpenVINO: {e}")
        
        def _preprocess_image_openvino(self, image: np.ndarray) -> np.ndarray:
            """Preprocesar imagen para OpenVINO"""
            import cv2
            
            # Redimensionar
            target_size = self.model_info.input_size
            resized = cv2.resize(image, target_size)
            
            # Convertir BGR a RGB
            rgb_image = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            
            # Normalizar a [0, 1]
            normalized = rgb_image.astype(np.float32) / 255.0
            
            # Cambiar formato de HWC a CHW
            transposed = np.transpose(normalized, (2, 0, 1))
            
            # Añadir dimensión de batch
            input_data = np.expand_dims(transposed, axis=0)
            
            return input_data
        
        def _postprocess_openvino_output(self, output_data: np.ndarray, 
                                    original_shape: tuple, **kwargs) -> List[Detection]:
            """Postprocesar salida de OpenVINO"""
            detections = []
            
            conf_threshold = kwargs.get('conf', self.model_info.confidence_threshold)
            
            # Formato típico: [batch, num_detections, 6] donde 6 = [x1, y1, x2, y2, conf, class_id]
            if len(output_data.shape) == 3:
                for detection in output_data[0]:  # Primer batch
                    if len(detection) >= 6:
                        x1, y1, x2, y2, confidence, class_id = detection[:6]
                        
                        if confidence >= conf_threshold:
                            # Escalar coordenadas a imagen original
                            h, w = original_shape[:2]
                            bbox = (int(x1 * w), int(y1 * h), int(x2 * w), int(y2 * h))
                            bbox = normalize_bbox(bbox, w, h)
                            
                            class_name = self.model_info.classes[int(class_id)] if int(class_id) < len(self.model_info.classes) else f"class_{int(class_id)}"
                            
                            det = Detection(
                                class_name=class_name,
                                confidence=float(confidence),
                                bbox=bbox,
                                metadata={'class_id': int(class_id), 'model_type': 'openvino'}
                            )
                            detections.append(det)
            
            return detections
        
        def get_model_info(self) -> Optional[ModelInfo]:
            """Obtener información del modelo OpenVINO"""
            return self.model_info
        
        def is_loaded(self) -> bool:
            """Verificar si el modelo OpenVINO está cargado"""
            return self.compiled_model is not None and self.model_info is not None
        
        def unload_model(self) -> bool:
            """Descargar modelo OpenVINO"""
            try:
                if self.compiled_model is not None:
                    del self.compiled_model
                    self.compiled_model = None
                self.model_info = None
                self.input_layer = None
                self.output_layer = None
                logger.info("✅ Modelo OpenVINO descargado")
                return True
            except Exception as e:
                logger.error(f"❌ Error descargando modelo OpenVINO: {e}")
                return False
        
        def get_supported_formats(self) -> List[str]:
            """Formatos soportados por OpenVINO"""
            return ['.xml', '.bin', '.onnx']


    # Factory para crear adaptadores
    def create_adapter(model_type: ModelType) -> UniversalModelInterface:
        """Factory para crear el adaptador correcto según el tipo de modelo"""
        adapters = {
            ModelType.YOLO: YOLOAdapter,
            ModelType.TENSORFLOW: TensorFlowAdapter,
            ModelType.PYTORCH: PyTorchAdapter,
            ModelType.ONNX: ONNXAdapter,
            ModelType.OPENVINO: OpenVINOAdapter
        }
        
        if model_type not in adapters:
            raise ValueError(f"Tipo de modelo no soportado: {model_type}")
        
        return adapters[model_type]()


    def detect_model_type(model_path: str) -> ModelType:
        """Detectar automáticamente el tipo de modelo según la extensión"""
        path = Path(model_path)
        extension = path.suffix.lower()
        
        # Mapeo de extensiones a tipos de modelo
        extension_map = {
            '.pt': ModelType.YOLO,  # Asumir YOLO por defecto para .pt
            '.pth': ModelType.PYTORCH,
            '.pkl': ModelType.PYTORCH,
            '.torchscript': ModelType.PYTORCH,
            '.onnx': ModelType.ONNX,
            '.pb': ModelType.TENSORFLOW,
            '.tflite': ModelType.TENSORFLOW,
            '.h5': ModelType.TENSORFLOW,
            '.keras': ModelType.TENSORFLOW,
            '.xml': ModelType.OPENVINO,
            '.bin': ModelType.OPENVINO,
            '.engine': ModelType.YOLO,  # TensorRT engine, soportado por YOLO
            '.ncnn': ModelType.YOLO,   # NCNN, soportado por YOLO
            '.edgetpu': ModelType.YOLO  # Edge TPU, soportado por YOLO
        }
        
        if extension in extension_map:
            return extension_map[extension]
        
        # Verificar si es un directorio (SavedModel de TensorFlow)
        if path.is_dir() and (path / 'saved_model.pb').exists():
            return ModelType.TENSORFLOW
        
        # Por defecto, asumir YOLO
        logger.warning(f"Extensión no reconocida: {extension}, asumiendo YOLO")
        return ModelType.YOLO