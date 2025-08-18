#!/usr/bin/env python3
"""
universal_detector.py - Detector Principal Universal
Sistema completo de detección que integra todos los componentes
"""
import cv2
import numpy as np
import threading
import queue
import time
import logging
from typing import List, Dict, Any, Optional, Callable, Tuple
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from interfaces import (
    UniversalDetectorInterface, Detection, ModelInfo,
    InferenceError, validate_image, filter_detections_by_confidence, 
    filter_detections_by_area
)
from model_manager import ModelManager

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ProcessingMode(Enum):
    """Modos de procesamiento"""
    REAL_TIME = "real_time"      # Procesamiento en tiempo real
    BATCH = "batch"              # Procesamiento por lotes
    ON_DEMAND = "on_demand"      # Procesamiento bajo demanda

class VideoSource(Enum):
    """Tipos de fuente de video"""
    WEBCAM = "webcam"
    FILE = "file"
    STREAM = "stream"
    IMAGE = "image"

@dataclass
class DetectionResult:
    """Resultado completo de detección"""
    frame: np.ndarray
    detections: List[Detection]
    processing_time: float
    timestamp: datetime
    frame_id: int
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class DetectorConfig:
    """Configuración del detector"""
    # Configuración del modelo
    confidence_threshold: float = 0.5
    nms_threshold: float = 0.4
    min_area: int = 100
    
    # Configuración de procesamiento
    processing_mode: ProcessingMode = ProcessingMode.REAL_TIME
    target_fps: int = 30
    resize_input: Optional[Tuple[int, int]] = None  # (width, height)
    
    # Configuración de filtros
    class_filter: Optional[List[str]] = None  # Clases a detectar
    roi: Optional[Tuple[int, int, int, int]] = None  # Region of Interest (x1, y1, x2, y2)
    
    # Configuración de visualización
    show_fps: bool = True
    show_confidence: bool = True
    draw_labels: bool = True
    draw_boxes: bool = True
    box_thickness: int = 2
    font_scale: float = 0.6
    
    # Configuración de performance
    max_queue_size: int = 10
    num_threads: int = 1
    enable_tracking: bool = False
    
    # Callbacks
    on_detection: Optional[Callable[[DetectionResult], None]] = None
    on_error: Optional[Callable[[Exception], None]] = None


class UniversalDetector(UniversalDetectorInterface):
    """
    Detector Universal de Objetos
    Integra ModelManager con capacidades de procesamiento en tiempo real
    """
    
    def __init__(self, config: Optional[DetectorConfig] = None):
        """
        Inicializar detector universal
        
        Args:
            config: Configuración del detector
        """
        self.config = config or DetectorConfig()
        self.model_manager = ModelManager(max_models=3, auto_cleanup=True)
        
        # Estado del detector
        self.is_running = False
        self.is_configured = False
        self.frame_counter = 0
        self.last_fps_time = time.time()
        self.fps_counter = 0
        self.current_fps = 0.0
        
        # Threading para procesamiento asíncrono
        self.processing_thread = None
        self.frame_queue = queue.Queue(maxsize=self.config.max_queue_size)
        self.result_queue = queue.Queue(maxsize=self.config.max_queue_size)
        self._stop_event = threading.Event()
        
        # Estadísticas
        self.stats = {
            'total_frames': 0,
            'total_detections': 0,
            'total_processing_time': 0.0,
            'avg_processing_time': 0.0,
            'errors': 0,
            'start_time': None
        }
        
        logger.info("🎯 UniversalDetector inicializado")
    
    def configure_model(self, model_path: str, **config) -> bool:
        """
        Configurar modelo para detección
        
        Args:
            model_path: Ruta al archivo del modelo
            **config: Configuración adicional del modelo
            
        Returns:
            bool: True si se configuró correctamente
        """
        try:
            logger.info(f"⚙️  Configurando modelo: {Path(model_path).name}")
            
            # Cargar modelo
            success = self.model_manager.load_model(model_path, **config)
            
            if success:
                # Actualizar configuración con parámetros del modelo
                model_info = self.model_manager.get_current_model_info()
                if model_info:
                    self.config.confidence_threshold = model_info.confidence_threshold
                    self.config.nms_threshold = model_info.nms_threshold
                
                self.is_configured = True
                logger.info("✅ Modelo configurado exitosamente")
                
                # Información del modelo
                logger.info(f"   📊 Tipo: {model_info.model_type.value}")
                logger.info(f"   🎯 Clases: {len(model_info.classes)}")
                logger.info(f"   📐 Input size: {model_info.input_size}")
                
                return True
            else:
                logger.error("❌ Error configurando modelo")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error en configure_model: {e}")
            if self.config.on_error:
                self.config.on_error(e)
            return False
    
    def process_frame(self, frame: np.ndarray) -> List[Detection]:
        """
        Procesar frame y retornar detecciones
        
        Args:
            frame: Frame a procesar (BGR)
            
        Returns:
            List[Detection]: Lista de detecciones
        """
        if not self.is_configured:
            raise InferenceError("Detector no está configurado")
        
        if not validate_image(frame):
            raise InferenceError("Frame inválido")
        
        try:
            start_time = time.time()
            
            # Aplicar ROI si está configurado
            processed_frame = self._apply_roi(frame)
            
            # Redimensionar si es necesario
            if self.config.resize_input:
                processed_frame = cv2.resize(processed_frame, self.config.resize_input)
            
            # Realizar detección
            detections = self.model_manager.predict(processed_frame,
                                                  conf=self.config.confidence_threshold,
                                                  iou=self.config.nms_threshold)
            
            # Aplicar filtros
            detections = self._apply_filters(detections)
            
            # Ajustar coordenadas si se aplicó redimensionamiento o ROI
            detections = self._adjust_coordinates(detections, frame.shape, processed_frame.shape)
            
            # Actualizar estadísticas
            processing_time = time.time() - start_time
            self._update_stats(len(detections), processing_time)
            
            return detections
            
        except Exception as e:
            self.stats['errors'] += 1
            logger.error(f"❌ Error procesando frame: {e}")
            if self.config.on_error:
                self.config.on_error(e)
            