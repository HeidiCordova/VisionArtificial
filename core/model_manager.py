#!/usr/bin/env python3
"""
model_manager.py - Gestor universal de modelos de IA
Maneja carga, hot-swapping y gestión de múltiples modelos
"""
import os
import time
import logging
import threading
from typing import Optional, Dict, Any, List
from pathlib import Path

from .interfaces import ModelManagerInterface, UniversalModelInterface, Detection
from .model_detector import UniversalModelDetector
from .model_adapters import ModelAdapterFactory

class UniversalModelManager(ModelManagerInterface):
    """Gestor universal que maneja cualquier tipo de modelo de IA"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.logger = logging.getLogger(__name__)
        self.config = config or {}
        
        # Estado del gestor
        self.current_adapter: Optional[UniversalModelInterface] = None
        self.current_model_path: Optional[str] = None
        self.is_loading = False
        self.last_load_time = 0
        
        # Detector automático de modelos
        self.model_detector = UniversalModelDetector()
        
        # Thread safety
        self._lock = threading.RLock()
        
        # Estadísticas
        self.stats = {
            'models_loaded': 0,
            'hot_swaps': 0,
            'total_predictions': 0,
            'load_times': [],
            'errors': 0
        }
        
        # Configuración por defecto
        self.default_config = {
            'confidence_threshold': 0.5,
            'max_detections': 100,
            'enable_gpu': True,
            'warm_up_on_load': True,
            'cache_models': False
        }
        
        # Cache de modelos (opcional)
        self.model_cache = {} if self.config.get('cache_models', False) else None
        
        self.logger.info("🏗️  UniversalModelManager inicializado")
    
    def load_model(self, model_path: str, config: Dict[str, Any] = None) -> bool:
        """
        Cargar modelo automáticamente detectando su tipo
        
        Args:
            model_path: Ruta al modelo
            config: Configuración específica del modelo
            
        Returns:
            True si se cargó exitosamente
        """
        with self._lock:
            if self.is_loading:
                self.logger.warning("⚠️  Ya hay un modelo cargándose, esperando...")
                return False
            
            self.is_loading = True
        
        try:
            start_time = time.time()
            
            # Verificar que el archivo existe
            if not os.path.exists(model_path):
                self.logger.error(f"❌ Archivo de modelo no encontrado: {model_path}")
                return False
            
            self.logger.info(f"🔍 Cargando modelo: {model_path}")
            
            # Detectar tipo de modelo automáticamente
            model_info = self.model_detector.detect_model_type(model_path)
            if not model_info:
                self.logger.error(f"❌ No se pudo detectar tipo de modelo: {model_path}")
                return False
            
            self.logger.info(f"🎯 Modelo detectado: {model_info.model_type} ({model_info.framework})")
            
            # Verificar caché si está habilitado
            if self.model_cache and model_path in self.model_cache:
                self.logger.info("📦 Cargando modelo desde caché...")
                adapter = self.model_cache[model_path]
            else:
                # Crear adaptador apropiado
                adapter = ModelAdapterFactory.create_adapter(model_info.model_type)
                if not adapter:
                    self.logger.error(f"❌ No hay adaptador disponible para: {model_info.model_type}")
                    return False
                
                # Cargar modelo en el adaptador
                load_config = self._merge_configs(config)
                if not adapter.load_model(model_path, load_config):
                    self.logger.error(f"❌ Error cargando modelo en adaptador")
                    return False
                
                # Guardar en caché si está habilitado
                if self.model_cache:
                    self.model_cache[model_path] = adapter
            
            # Realizar warm-up si está configurado
            if self.config.get('warm_up_on_load', True):
                self.logger.info("🔥 Realizando warm-up del modelo...")
                if not adapter.warm_up():
                    self.logger.warning("⚠️  Warm-up falló, pero continuando...")
            
            # Descargar modelo anterior si existe
            if self.current_adapter and self.current_adapter != adapter:
                try:
                    self.current_adapter.unload_model()
                except Exception as e:
                    self.logger.warning(f"⚠️  Error descargando modelo anterior: {e}")
            
            # Establecer como modelo actual
            self.current_adapter = adapter
            self.current_model_path = model_path
            
            # Actualizar estadísticas
            load_time = time.time() - start_time
            self.stats['models_loaded'] += 1
            self.stats['load_times'].append(load_time)
            self.last_load_time = load_time
            
            self.logger.info(f"✅ Modelo cargado exitosamente en {load_time:.2f}s")
            self.logger.info(f"📊 Clases disponibles: {len(adapter.get_classes())}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Error cargando modelo: {e}")
            self.stats['errors'] += 1
            return False
        finally:
            self.is_loading = False
    
    def switch_model(self, model_path: str, config: Dict[str, Any] = None) -> bool:
        """
        Cambiar modelo en caliente (hot-swap)
        
        Args:
            model_path: Ruta al nuevo modelo
            config: Configuración del nuevo modelo
            
        Returns:
            True si el cambio fue exitoso
        """
        self.logger.info(f"🔄 Iniciando hot-swap a modelo: {model_path}")
        
        # Verificar si ya es el modelo actual
        if self.current_model_path == model_path:
            self.logger.info("ℹ️  El modelo solicitado ya está cargado")
            return True
        
        # Realizar cambio
        success = self.load_model(model_path, config)
        
        if success:
            self.stats['hot_swaps'] += 1
            self.logger.info("✅ Hot-swap completado exitosamente")
        else:
            self.logger.error("❌ Hot-swap falló")
        
        return success
    
    def get_current_model(self) -> Optional[UniversalModelInterface]:
        """Obtener adaptador del modelo actual"""
        return self.current_adapter
    
    def predict(self, frame, confidence_threshold: float = None, 
                max_detections: int = None, **kwargs) -> List[Detection]:
        """
        Realizar predicción con el modelo actual
        
        Args:
            frame: Frame de entrada
            confidence_threshold: Umbral de confianza (usa default si None)
            max_detections: Máximo número de detecciones (usa default si None)
            **kwargs: Argumentos adicionales para el modelo
            
        Returns:
            Lista de detecciones
        """
        if not self.is_model_loaded():
            self.logger.warning("⚠️  No hay modelo cargado para predicción")
            return []
        
        try:
            # Usar valores por defecto si no se especifican
            if confidence_threshold is None:
                confidence_threshold = self.config.get('confidence_threshold', 0.5)
            
            if max_detections is None:
                max_detections = self.config.get('max_detections', 100)
            
            # Realizar predicción
            detections = self.current_adapter.predict(frame, confidence_threshold, **kwargs)
            
            # Limitar número de detecciones si es necesario
            if len(detections) > max_detections:
                # Ordenar por confianza y tomar las mejores
                detections = sorted(detections, key=lambda x: x.confidence, reverse=True)
                detections = detections[:max_detections]
                self.logger.debug(f"🔢 Limitado a {max_detections} detecciones")
            
            # Actualizar estadísticas
            self.stats['total_predictions'] += 1
            
            return detections
            
        except Exception as e:
            self.logger.error(f"❌ Error en predicción: {e}")
            self.stats['errors'] += 1
            return []
    
    def is_model_loaded(self) -> bool:
        """Verificar si hay un modelo cargado"""
        return (self.current_adapter is not None and 
                self.current_adapter.is_loaded())
    
    def unload_current_model(self) -> bool:
        """Descargar modelo actual"""
        with self._lock:
            if not self.current_adapter:
                self.logger.info("ℹ️  No hay modelo para descargar")
                return True
            
            try:
                model_path = self.current_model_path
                success = self.current_adapter.unload_model()
                
                if success:
                    self.current_adapter = None
                    self.current_model_path = None
                    self.logger.info(f"🗑️  Modelo descargado: {model_path}")
                else:
                    self.logger.error("❌ Error descargando modelo")
                
                return success
                
            except Exception as e:
                self.logger.error(f"❌ Error descargando modelo: {e}")
                return False
    
    def get_model_info(self) -> Optional[Dict[str, Any]]:
        """Obtener información del modelo actual"""
        if not self.current_adapter:
            return None
        
        try:
            model_info = self.current_adapter.get_model_info()
            classes = self.current_adapter.get_classes()
            
            return {
                'file_path': model_info.file_path,
                'model_type': model_info.model_type,
                'framework': model_info.framework,
                'format': model_info.format,
                'classes_count': len(classes),
                'classes': classes[:10],  # Primeras 10 clases
                'input_shape': model_info.input_shape,
                'metadata': model_info.metadata,
                'load_time': self.last_load_time,
                'is_loaded': True
            }
        except Exception as e:
            self.logger.error(f"❌ Error obteniendo info del modelo: {e}")
            return None
    
    def get_supported_formats(self) -> List[str]:
        """Obtener formatos de modelo soportados"""
        return self.model_detector.get_supported_formats()
    
    def get_statistics(self) -> Dict[str, Any]:
        """Obtener estadísticas del gestor"""
        stats = self.stats.copy()