#!/usr/bin/env python3
"""
model_manager.py - Gestor Universal de Modelos de IA
Sistema inteligente para gestión, carga y cambio en caliente de modelos
"""
import os
import threading
import time
import logging
from typing import Optional, Dict, Any, List
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np

from interfaces import (
    ModelManagerInterface, UniversalModelInterface, ModelInfo, Detection,
    ModelType, ModelLoadError, InferenceError
)
from model_detector import ModelDetector

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ModelStats:
    """Estadísticas de uso del modelo"""
    load_time: float = 0.0
    total_inferences: int = 0
    total_inference_time: float = 0.0
    avg_inference_time: float = 0.0
    last_inference: Optional[datetime] = None
    errors: int = 0
    memory_usage_mb: float = 0.0
    
    def update_inference(self, inference_time: float):
        """Actualizar estadísticas de inferencia"""
        self.total_inferences += 1
        self.total_inference_time += inference_time
        self.avg_inference_time = self.total_inference_time / self.total_inferences
        self.last_inference = datetime.now()

@dataclass
class ModelEntry:
    """Entrada de modelo en el manager"""
    adapter: UniversalModelInterface
    info: ModelInfo
    stats: ModelStats = field(default_factory=ModelStats)
    is_active: bool = False
    load_timestamp: datetime = field(default_factory=datetime.now)


class ModelManager(ModelManagerInterface):
    """
    Gestor universal de modelos con soporte para hot-swapping
    y gestión inteligente de recursos
    """
    
    def __init__(self, max_models: int = 3, auto_cleanup: bool = True):
        """
        Inicializar gestor de modelos
        
        Args:
            max_models: Máximo número de modelos en memoria
            auto_cleanup: Limpiar modelos automáticamente cuando se alcanza el límite
        """
        self.detector = ModelDetector()
        self.models: Dict[str, ModelEntry] = {}
        self.current_model_path: Optional[str] = None
        
        # Configuración
        self.max_models = max_models
        self.auto_cleanup = auto_cleanup
        
        # Threading para operaciones concurrentes
        self._lock = threading.RLock()
        self._loading = False
        
        logger.info(f"🎛️  ModelManager inicializado - Max modelos: {max_models}")
    
    def load_model(self, model_path: str, **kwargs) -> bool:
        """
        Cargar modelo automáticamente detectando su tipo
        
        Args:
            model_path: Ruta al archivo del modelo
            **kwargs: Parámetros específicos del modelo
            
        Returns:
            bool: True si se cargó correctamente
        """
        with self._lock:
            try:
                logger.info(f"📥 Cargando modelo: {Path(model_path).name}")
                
                # Verificar si el modelo ya está cargado
                if model_path in self.models:
                    logger.info("✅ Modelo ya está en memoria, activando...")
                    self.current_model_path = model_path
                    self.models[model_path].is_active = True
                    self._deactivate_others(model_path)
                    return True
                
                # Verificar límite de modelos
                if len(self.models) >= self.max_models:
                    if self.auto_cleanup:
                        self._cleanup_oldest_model()
                    else:
                        logger.warning(f"⚠️  Límite de modelos alcanzado ({self.max_models})")
                        return False
                
                # Detectar tipo de modelo y obtener adaptador
                start_time = time.time()
                adapter = self.detector.get_adapter_for_model(model_path)
                
                if not adapter:
                    logger.error(f"❌ No se pudo crear adaptador para: {model_path}")
                    return False
                
                # Cargar modelo
                self._loading = True
                success = adapter.load_model(model_path, **kwargs)
                self._loading = False
                
                if not success:
                    logger.error(f"❌ Error cargando modelo: {model_path}")
                    return False
                
                # Obtener información del modelo
                model_info = adapter.get_model_info()
                if not model_info:
                    logger.error(f"❌ No se pudo obtener información del modelo: {model_path}")
                    return False
                
                # Crear entrada del modelo
                load_time = time.time() - start_time
                stats = ModelStats(load_time=load_time)
                
                entry = ModelEntry(
                    adapter=adapter,
                    info=model_info,
                    stats=stats,
                    is_active=True
                )
                
                # Registrar modelo
                self.models[model_path] = entry
                self.current_model_path = model_path
                self._deactivate_others(model_path)
                
                # Estimar uso de memoria
                self._estimate_memory_usage(entry)
                
                logger.info(f"✅ Modelo cargado exitosamente en {load_time:.2f}s")
                logger.info(f"   📊 Tipo: {model_info.model_type.value}")
                logger.info(f"   🎯 Clases: {len(model_info.classes)}")
                logger.info(f"   💾 Memoria estimada: {stats.memory_usage_mb:.1f}MB")
                
                return True
                
            except Exception as e:
                self._loading = False
                logger.error(f"❌ Error cargando modelo {model_path}: {e}")
                return False
    
    def predict(self, image: np.ndarray, **kwargs) -> List[Detection]:
        """
        Realizar predicción con el modelo actual
        
        Args:
            image: Imagen como array numpy (BGR)
            **kwargs: Parámetros de inferencia
            
        Returns:
            List[Detection]: Lista de detecciones
        """
        with self._lock:
            if not self.is_model_loaded():
                raise InferenceError("No hay modelo activo cargado")
            
            current_entry = self.models[self.current_model_path]
            
            try:
                start_time = time.time()
                
                # Realizar predicción
                detections = current_entry.adapter.predict(image, **kwargs)
                
                # Actualizar estadísticas
                inference_time = time.time() - start_time
                current_entry.stats.update_inference(inference_time)
                
                logger.debug(f"🔍 Predicción completada: {len(detections)} detecciones en {inference_time:.3f}s")
                
                return detections
                
            except Exception as e:
                current_entry.stats.errors += 1
                logger.error(f"❌ Error en predicción: {e}")
                raise InferenceError(f"Error en predicción: {e}")
    
    def hot_swap_model(self, new_model_path: str, **kwargs) -> bool:
        """
        Cambiar modelo sin interrumpir el servicio
        
        Args:
            new_model_path: Ruta al nuevo modelo
            **kwargs: Parámetros del nuevo modelo
            
        Returns:
            bool: True si el cambio fue exitoso
        """
        logger.info(f"🔄 Iniciando hot-swap hacia: {Path(new_model_path).name}")
        
        # Cargar nuevo modelo en background
        old_model_path = self.current_model_path
        success = self.load_model(new_model_path, **kwargs)
        
        if success:
            logger.info(f"✅ Hot-swap completado exitosamente")
            if old_model_path and old_model_path != new_model_path:
                logger.info(f"   📤 Modelo anterior: {Path(old_model_path).name}")
            return True
        else:
            logger.error(f"❌ Hot-swap falló, manteniendo modelo actual")
            return False
    
    def get_current_model_info(self) -> Optional[ModelInfo]:
        """
        Obtener información del modelo actual
        
        Returns:
            ModelInfo: Información del modelo activo o None
        """
        with self._lock:
            if self.current_model_path and self.current_model_path in self.models:
                return self.models[self.current_model_path].info
            return None
    
    def is_model_loaded(self) -> bool:
        """
        Verificar si hay un modelo cargado
        
        Returns:
            bool: True si hay modelo activo
        """
        with self._lock:
            return (self.current_model_path is not None and 
                   self.current_model_path in self.models and
                   self.models[self.current_model_path].is_active)
    
    def list_loaded_models(self) -> Dict[str, Dict[str, Any]]:
        """
        Listar todos los modelos cargados en memoria
        
        Returns:
            Dict: Información de todos los modelos
        """
        with self._lock:
            result = {}
            for path, entry in self.models.items():
                result[path] = {
                    'name': Path(path).name,
                    'type': entry.info.model_type.value,
                    'is_active': entry.is_active,
                    'classes': len(entry.info.classes),
                    'input_size': entry.info.input_size,
                    'load_time': entry.stats.load_time,
                    'total_inferences': entry.stats.total_inferences,
                    'avg_inference_time': entry.stats.avg_inference_time,
                    'errors': entry.stats.errors,
                    'memory_mb': entry.stats.memory_usage_mb,
                    'last_inference': entry.stats.last_inference.isoformat() if entry.stats.last_inference else None
                }
            return result
    
    def get_model_stats(self, model_path: Optional[str] = None) -> Optional[ModelStats]:
        """
        Obtener estadísticas de un modelo específico o el actual
        
        Args:
            model_path: Ruta del modelo (None para modelo actual)
            
        Returns:
            ModelStats: Estadísticas del modelo o None
        """
        with self._lock:
            target_path = model_path or self.current_model_path
            if target_path and target_path in self.models:
                return self.models[target_path].stats
            return None
    
    def unload_model(self, model_path: Optional[str] = None) -> bool:
        """
        Descargar un modelo específico o el actual
        
        Args:
            model_path: Ruta del modelo (None para modelo actual)
            
        Returns:
            bool: True si se descargó correctamente
        """
        with self._lock:
            target_path = model_path or self.current_model_path
            
            if not target_path or target_path not in self.models:
                logger.warning(f"⚠️  Modelo no encontrado para descargar: {target_path}")
                return False
            
            try:
                entry = self.models[target_path]
                
                # Descargar modelo
                entry.adapter.unload_model()
                
                # Remover de memoria
                del self.models[target_path]
                
                # Si era el modelo actual, limpiar referencia
                if target_path == self.current_model_path:
                    self.current_model_path = None
                    
                    # Activar otro modelo si está disponible
                    if self.models:
                        next_path = next(iter(self.models.keys()))
                        self.current_model_path = next_path
                        self.models[next_path].is_active = True
                        logger.info(f"🔄 Activado modelo alternativo: {Path(next_path).name}")
                
                logger.info(f"✅ Modelo descargado: {Path(target_path).name}")
                return True
                
            except Exception as e:
                logger.error(f"❌ Error descargando modelo {target_path}: {e}")
                return False
    
    def unload_all_models(self) -> bool:
        """
        Descargar todos los modelos
        
        Returns:
            bool: True si se descargaron todos correctamente
        """
        with self._lock:
            success = True
            model_paths = list(self.models.keys())
            
            for path in model_paths:
                if not self.unload_model(path):
                    success = False
            
            self.current_model_path = None
            
            logger.info(f"✅ Descargados {len(model_paths)} modelos")
            return success
    
    def optimize_memory(self) -> bool:
        """
        Optimizar uso de memoria descargando modelos menos usados
        
        Returns:
            bool: True si se realizó optimización
        """
        with self._lock:
            if len(self.models) <= 1:
                return False
            
            # Ordenar por uso (menos inferencias primero)
            sorted_models = sorted(
                self.models.items(),
                key=lambda x: (x[1].is_active, x[1].stats.total_inferences)
            )
            
            # Mantener solo los más usados
            keep_count = max(1, self.max_models // 2)
            to_remove = sorted_models[:-keep_count]
            
            removed = 0
            for path, entry in to_remove:
                if not entry.is_active:  # No remover modelo activo
                    self.unload_model(path)
                    removed += 1
            
            if removed > 0:
                logger.info(f"🧹 Optimización de memoria: {removed} modelos descargados")
                return True
            
            return False
    
    def _deactivate_others(self, active_path: str):
        """Desactivar todos los modelos excepto el especificado"""
        for path, entry in self.models.items():
            entry.is_active = (path == active_path)
    
    def _cleanup_oldest_model(self):
        """Limpiar el modelo más antiguo y menos usado"""
        if not self.models:
            return
        
        # Encontrar modelo menos prioritario (no activo y menos usado)
        candidates = [
            (path, entry) for path, entry in self.models.items()
            if not entry.is_active
        ]
        
        if not candidates:
            # Si todos están activos, tomar el más antiguo
            candidates = list(self.models.items())
        
        # Ordenar por prioridad (menos inferencias y más antiguo primero)
        candidates.sort(key=lambda x: (x[1].stats.total_inferences, x[1].load_timestamp))
        
        if candidates:
            oldest_path = candidates[0][0]
            logger.info(f"🧹 Limpiando modelo más antiguo: {Path(oldest_path).name}")
            self.unload_model(oldest_path)
    
    def _estimate_memory_usage(self, entry: ModelEntry):
        """Estimar uso de memoria del modelo"""
        try:
            import psutil
            import os
            
            # Obtener uso de memoria actual del proceso
            process = psutil.Process(os.getpid())
            memory_mb = process.memory_info().rss / 1024 / 1024
            
            # Estimación básica basada en el archivo
            file_size_mb = os.path.getsize(entry.info.path) / 1024 / 1024
            
            # La memoria real suele ser 1.5-3x el tamaño del archivo
            estimated_mb = file_size_mb * 2
            
            entry.stats.memory_usage_mb = estimated_mb
            
        except Exception as e:
            logger.debug(f"No se pudo estimar memoria: {e}")
            entry.stats.memory_usage_mb = 0.0
    
    def get_system_info(self) -> Dict[str, Any]:
        """
        Obtener información del sistema y estado del manager
        
        Returns:
            Dict: Información del sistema
        """
        info = {
            'models_loaded': len(self.models),
            'max_models': self.max_models,
            'current_model': Path(self.current_model_path).name if self.current_model_path else None,
            'auto_cleanup': self.auto_cleanup,
            'is_loading': self._loading,
            'total_memory_mb': sum(entry.stats.memory_usage_mb for entry in self.models.values())
        }
        
        try:
            import psutil
            import os
            
            process = psutil.Process(os.getpid())
            info['system'] = {
                'cpu_percent': process.cpu_percent(),
                'memory_mb': process.memory_info().rss / 1024 / 1024,
                'threads': process.num_threads()
            }
        except ImportError:
            info['system'] = {'info': 'psutil no disponible'}
        
        return info
    
    def benchmark_model(self, test_image: Optional[np.ndarray] = None, 
                       iterations: int = 10) -> Dict[str, Any]:
        """
        Realizar benchmark del modelo actual
        
        Args:
            test_image: Imagen de prueba (se genera una si no se proporciona)
            iterations: Número de iteraciones
            
        Returns:
            Dict: Resultados del benchmark
        """
        if not self.is_model_loaded():
            raise InferenceError("No hay modelo cargado para benchmark")
        
        # Generar imagen de prueba si no se proporciona
        if test_image is None:
            current_info = self.get_current_model_info()
            h, w = current_info.input_size[1], current_info.input_size[0]
            test_image = np.random.randint(0, 255, (h, w, 3), dtype=np.uint8)
        
        logger.info(f"🏁 Iniciando benchmark - {iterations} iteraciones")
        
        times = []
        errors = 0
        
        for i in range(iterations):
            try:
                start_time = time.time()
                detections = self.predict(test_image)
                inference_time = time.time() - start_time
                times.append(inference_time)
                
                logger.debug(f"   Iteración {i+1}/{iterations}: {inference_time:.3f}s, {len(detections)} detecciones")
                
            except Exception as e:
                errors += 1
                logger.warning(f"   Error en iteración {i+1}: {e}")
        
        if times:
            results = {
                'iterations': len(times),
                'errors': errors,
                'min_time': min(times),
                'max_time': max(times),
                'avg_time': sum(times) / len(times),
                'median_time': sorted(times)[len(times) // 2],
                'total_time': sum(times),
                'fps_avg': 1.0 / (sum(times) / len(times)) if times else 0,
                'model': Path(self.current_model_path).name
            }
            
            logger.info(f"📊 Benchmark completado:")
            logger.info(f"   ⚡ FPS promedio: {results['fps_avg']:.1f}")
            logger.info(f"   ⏱️  Tiempo promedio: {results['avg_time']:.3f}s")
            logger.info(f"   📈 Min/Max: {results['min_time']:.3f}s / {results['max_time']:.3f}s")
            
            return results
        else:
            raise InferenceError("Todas las iteraciones del benchmark fallaron")
    
    def __enter__(self):
        """Context manager entry"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - limpiar recursos"""
        self.unload_all_models()
        logger.info("✅ ModelManager limpiado")
    
    def __del__(self):
        """Destructor - limpiar recursos"""
        try:
            self.unload_all_models()
        except:
            pass


# Función de utilidad para crear manager configurado
def create_model_manager(max_models: int = 3, auto_cleanup: bool = True) -> ModelManager:
    """
    Crear un ModelManager configurado
    
    Args:
        max_models: Máximo número de modelos en memoria
        auto_cleanup: Limpiar automáticamente cuando se alcanza el límite
        
    Returns:
        ModelManager: Manager configurado
    """
    return ModelManager(max_models=max_models, auto_cleanup=auto_cleanup)


# Ejemplo de uso
if __name__ == "__main__":
    # Crear manager
    with create_model_manager(max_models=2) as manager:
        # Cargar modelo
        model_path = "yolo_model.pt"  # Reemplazar con ruta real
        
        if os.path.exists(model_path):
            success = manager.load_model(model_path)
            
            if success:
                # Información del modelo
                info = manager.get_current_model_info()
                print(f"Modelo cargado: {info.model_type.value}")
                
                # Benchmark
                try:
                    results = manager.benchmark_model(iterations=5)
                    print(f"FPS: {results['fps_avg']:.1f}")
                except Exception as e:
                    print(f"Error en benchmark: {e}")
                
                # Estadísticas
                stats = manager.get_model_stats()
                print(f"Inferencias totales: {stats.total_inferences}")
                
                # Información del sistema
                system_info = manager.get_system_info()
                print(f"Modelos cargados: {system_info['models_loaded']}")
        else:
            print(f"Archivo de modelo no encontrado: {model_path}")