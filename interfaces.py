#!/usr/bin/env python3
"""
interfaces.py - Interfaces comunes para la Arquitectura Universal
Define contratos para todos los componentes del sistema
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import numpy as np

class ModelType(Enum):
    """Tipos de modelos soportados"""
    YOLO = "yolo"
    TENSORFLOW = "tensorflow"
    PYTORCH = "pytorch"
    ONNX = "onnx"
    OPENCV_DNN = "opencv_dnn"
    UNKNOWN = "unknown"

@dataclass
class Detection:
    """Clase estándar para todas las detecciones"""
    class_name: str
    confidence: float
    bbox: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        """Validaciones básicas"""
        if self.confidence < 0 or self.confidence > 1:
            raise ValueError(f"Confidence debe estar entre 0 y 1, recibido: {self.confidence}")
        
        if len(self.bbox) != 4:
            raise ValueError(f"BBox debe tener 4 valores (x1,y1,x2,y2), recibido: {len(self.bbox)}")
        
        if self.metadata is None:
            self.metadata = {}
    
    @property
    def center(self) -> Tuple[int, int]:
        """Centro del bounding box"""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)
    
    @property
    def area(self) -> int:
        """Área del bounding box"""
        x1, y1, x2, y2 = self.bbox
        return (x2 - x1) * (y2 - y1)
    
    def __str__(self):
        return f"Detection({self.class_name}, {self.confidence:.2f}, {self.bbox})"

@dataclass
class ModelInfo:
    """Información del modelo cargado"""
    path: str
    model_type: ModelType
    input_size: Tuple[int, int]  # (width, height)
    classes: List[str]
    confidence_threshold: float = 0.5
    nms_threshold: float = 0.4
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

class UniversalModelInterface(ABC):
    """Interfaz común para todos los adaptadores de modelos"""
    
    @abstractmethod
    def load_model(self, model_path: str, **kwargs) -> bool:
        """
        Cargar modelo desde archivo
        
        Args:
            model_path: Ruta al archivo del modelo
            **kwargs: Parámetros específicos del modelo
            
        Returns:
            bool: True si se cargó correctamente
        """
        pass
    
    @abstractmethod
    def predict(self, image: np.ndarray, **kwargs) -> List[Detection]:
        """
        Realizar predicción en imagen
        
        Args:
            image: Imagen como array numpy (BGR)
            **kwargs: Parámetros de inferencia
            
        Returns:
            List[Detection]: Lista de detecciones encontradas
        """
        pass
    
    @abstractmethod
    def get_model_info(self) -> Optional[ModelInfo]:
        """
        Obtener información del modelo cargado
        
        Returns:
            ModelInfo: Información del modelo o None si no hay modelo
        """
        pass
    
    @abstractmethod
    def is_loaded(self) -> bool:
        """
        Verificar si hay un modelo cargado
        
        Returns:
            bool: True si hay modelo cargado
        """
        pass
    
    @abstractmethod
    def unload_model(self) -> bool:
        """
        Descargar modelo actual
        
        Returns:
            bool: True si se descargó correctamente
        """
        pass
    
    @abstractmethod
    def get_supported_formats(self) -> List[str]:
        """
        Obtener formatos de archivo soportados
        
        Returns:
            List[str]: Lista de extensiones soportadas (ej: ['.pt', '.onnx'])
        """
        pass
    
    @property
    @abstractmethod
    def model_type(self) -> ModelType:
        """Tipo de modelo que maneja este adaptador"""
        pass

class ModelDetectorInterface(ABC):
    """Interfaz para auto-detección de tipos de modelo"""
    
    @abstractmethod
    def detect_model_type(self, model_path: str) -> ModelType:
        """
        Detectar tipo de modelo por archivo
        
        Args:
            model_path: Ruta al archivo del modelo
            
        Returns:
            ModelType: Tipo de modelo detectado
        """
        pass
    
    @abstractmethod
    def get_adapter_for_model(self, model_path: str) -> Optional[UniversalModelInterface]:
        """
        Obtener adaptador apropiado para el modelo
        
        Args:
            model_path: Ruta al archivo del modelo
            
        Returns:
            UniversalModelInterface: Adaptador apropiado o None
        """
        pass

class ModelManagerInterface(ABC):
    """Interfaz para gestor de modelos"""
    
    @abstractmethod
    def load_model(self, model_path: str, **kwargs) -> bool:
        """Cargar modelo automáticamente"""
        pass
    
    @abstractmethod
    def predict(self, image: np.ndarray, **kwargs) -> List[Detection]:
        """Realizar predicción con modelo actual"""
        pass
    
    @abstractmethod
    def hot_swap_model(self, new_model_path: str, **kwargs) -> bool:
        """Cambiar modelo sin reiniciar sistema"""
        pass
    
    @abstractmethod
    def get_current_model_info(self) -> Optional[ModelInfo]:
        """Obtener información del modelo actual"""
        pass
    
    @abstractmethod
    def is_model_loaded(self) -> bool:
        """Verificar si hay modelo cargado"""
        pass

class UniversalDetectorInterface(ABC):
    """Interfaz para el detector universal"""
    
    @abstractmethod
    def configure_model(self, model_path: str, **config) -> bool:
        """Configurar modelo para detección"""
        pass
    
    @abstractmethod
    def process_frame(self, frame: np.ndarray) -> List[Detection]:
        """Procesar frame y retornar detecciones"""
        pass
    
    @abstractmethod
    def update_config(self, **config) -> bool:
        """Actualizar configuración en tiempo real"""
        pass

# Excepciones específicas
class ModelLoadError(Exception):
    """Error al cargar modelo"""
    pass

class ModelNotFoundError(Exception):
    """Modelo no encontrado"""
    pass

class UnsupportedModelError(Exception):
    """Tipo de modelo no soportado"""
    pass

class InferenceError(Exception):
    """Error durante inferencia"""
    pass

# Utilidades comunes
def validate_image(image: np.ndarray) -> bool:
    """Validar que la imagen sea válida para procesamiento"""
    if image is None:
        return False
    
    if not isinstance(image, np.ndarray):
        return False
    
    if len(image.shape) != 3:
        return False
    
    if image.shape[2] != 3:  # BGR
        return False
    
    return True

def normalize_bbox(bbox: Tuple[int, int, int, int], 
                  img_width: int, img_height: int) -> Tuple[int, int, int, int]:
    """Normalizar bounding box a límites de imagen"""
    x1, y1, x2, y2 = bbox
    
    x1 = max(0, min(x1, img_width - 1))
    y1 = max(0, min(y1, img_height - 1))
    x2 = max(x1 + 1, min(x2, img_width))
    y2 = max(y1 + 1, min(y2, img_height))
    
    return (int(x1), int(y1), int(x2), int(y2))

def filter_detections_by_confidence(detections: List[Detection], 
                                  threshold: float) -> List[Detection]:
    """Filtrar detecciones por umbral de confianza"""
    return [det for det in detections if det.confidence >= threshold]

def filter_detections_by_area(detections: List[Detection], 
                            min_area: int = 100) -> List[Detection]:
    """Filtrar detecciones por área mínima"""
    return [det for det in detections if det.area >= min_area]