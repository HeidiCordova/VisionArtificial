#!/usr/bin/env python3
"""
interfaces.py - Interfaces universales para modelos de IA
Define contratos comunes para todos los adaptadores de modelos
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import numpy as np

@dataclass
class Detection:
    """Clase estándar para detecciones - compatible con todos los modelos"""
    class_name: str
    confidence: float
    bbox: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    metadata: Dict[str, Any]
    
    def __post_init__(self):
        """Validar datos de detección"""
        if not 0 <= self.confidence <= 1:
            raise ValueError(f"Confidence debe estar entre 0 y 1, recibido: {self.confidence}")
        
        if len(self.bbox) != 4:
            raise ValueError(f"bbox debe tener 4 elementos (x1,y1,x2,y2), recibido: {self.bbox}")
    
    @property
    def center_x(self) -> int:
        """Centro X del bounding box"""
        return (self.bbox[0] + self.bbox[2]) // 2
    
    @property
    def center_y(self) -> int:
        """Centro Y del bounding box"""
        return (self.bbox[1] + self.bbox[3]) // 2
    
    @property
    def width(self) -> int:
        """Ancho del bounding box"""
        return self.bbox[2] - self.bbox[0]
    
    @property
    def height(self) -> int:
        """Alto del bounding box"""
        return self.bbox[3] - self.bbox[1]
    
    @property
    def area(self) -> int:
        """Área del bounding box"""
        return self.width * self.height
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertir a diccionario para JSON/MQTT"""
        return {
            "class_name": self.class_name,
            "confidence": self.confidence,
            "bbox": self.bbox,
            "center": (self.center_x, self.center_y),
            "area": self.area,
            "metadata": self.metadata
        }

@dataclass
class ModelInfo:
    """Información de modelo detectado automáticamente"""
    file_path: str
    model_type: str  # 'yolo', 'tensorflow', 'pytorch', 'onnx'
    format: str      # 'pt', 'pb', 'pth', 'onnx'
    framework: str   # 'ultralytics', 'tensorflow', 'torch', 'onnxruntime'
    version: Optional[str] = None
    classes: Optional[List[str]] = None
    input_shape: Optional[Tuple[int, ...]] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

class UniversalModelInterface(ABC):
    """Interface común para todos los adaptadores de modelos"""
    
    @abstractmethod
    def load_model(self, model_path: str, config: Dict[str, Any] = None) -> bool:
        """
        Cargar modelo desde archivo
        
        Args:
            model_path: Ruta al archivo del modelo
            config: Configuración específica del modelo
            
        Returns:
            True si se cargó exitosamente
        """
        pass
    
    @abstractmethod
    def predict(self, frame: np.ndarray, confidence_threshold: float = 0.5) -> List[Detection]:
        """
        Realizar predicción en frame
        
        Args:
            frame: Frame de video (numpy array)
            confidence_threshold: Umbral de confianza mínimo
            
        Returns:
            Lista de detecciones
        """
        pass
    
    @abstractmethod
    def get_classes(self) -> List[str]:
        """Obtener lista de clases del modelo"""
        pass
    
    @abstractmethod
    def get_model_info(self) -> ModelInfo:
        """Obtener información del modelo"""
        pass
    
    @abstractmethod
    def is_loaded(self) -> bool:
        """Verificar si el modelo está cargado"""
        pass
    
    @abstractmethod
    def unload_model(self) -> bool:
        """Descargar modelo de memoria"""
        pass
    
    def warm_up(self, input_shape: Tuple[int, int, int] = (640, 640, 3)) -> bool:
        """
        Realizar warm-up del modelo con datos dummy
        
        Args:
            input_shape: Forma de entrada (height, width, channels)
            
        Returns:
            True si el warm-up fue exitoso
        """
        try:
            dummy_frame = np.random.randint(0, 255, input_shape, dtype=np.uint8)
            _ = self.predict(dummy_frame, confidence_threshold=0.1)
            return True
        except Exception as e:
            print(f"⚠️  Warm-up falló: {e}")
            return False
    
    def filter_detections_by_class(self, detections: List[Detection], 
                                 allowed_classes: List[str]) -> List[Detection]:
        """
        Filtrar detecciones por clases permitidas
        
        Args:
            detections: Lista de detecciones
            allowed_classes: Clases permitidas
            
        Returns:
            Lista filtrada de detecciones
        """
        return [d for d in detections if d.class_name in allowed_classes]
    
    def filter_detections_by_confidence(self, detections: List[Detection], 
                                      min_confidence: float) -> List[Detection]:
        """
        Filtrar detecciones por confianza mínima
        
        Args:
            detections: Lista de detecciones
            min_confidence: Confianza mínima
            
        Returns:
            Lista filtrada de detecciones
        """
        return [d for d in detections if d.confidence >= min_confidence]
    
    def filter_detections_by_area(self, detections: List[Detection], 
                                min_area: int = 100, max_area: int = None) -> List[Detection]:
        """
        Filtrar detecciones por área del bounding box
        
        Args:
            detections: Lista de detecciones
            min_area: Área mínima
            max_area: Área máxima (None = sin límite)
            
        Returns:
            Lista filtrada de detecciones
        """
        filtered = [d for d in detections if d.area >= min_area]
        
        if max_area is not None:
            filtered = [d for d in filtered if d.area <= max_area]
            
        return filtered

class ModelDetectorInterface(ABC):
    """Interface para detección automática de tipo de modelo"""
    
    @abstractmethod
    def detect_model_type(self, model_path: str) -> Optional[ModelInfo]:
        """
        Detectar tipo de modelo automáticamente
        
        Args:
            model_path: Ruta al archivo del modelo
            
        Returns:
            ModelInfo con información detectada o None si no se pudo detectar
        """
        pass
    
    @abstractmethod
    def get_supported_formats(self) -> List[str]:
        """Obtener formatos soportados"""
        pass

class ModelManagerInterface(ABC):
    """Interface para gestor de modelos"""
    
    @abstractmethod
    def load_model(self, model_path: str, config: Dict[str, Any] = None) -> bool:
        """Cargar modelo"""
        pass
    
    @abstractmethod
    def switch_model(self, model_path: str, config: Dict[str, Any] = None) -> bool:
        """Cambiar modelo en caliente (hot-swap)"""
        pass
    
    @abstractmethod
    def get_current_model(self) -> Optional[UniversalModelInterface]:
        """Obtener modelo actual"""
        pass
    
    @abstractmethod
    def predict(self, frame: np.ndarray, **kwargs) -> List[Detection]:
        """Realizar predicción con modelo actual"""
        pass
    
    @abstractmethod
    def is_model_loaded(self) -> bool:
        """Verificar si hay un modelo cargado"""
        pass
    
    @abstractmethod
    def unload_current_model(self) -> bool:
        """Descargar modelo actual"""
        pass