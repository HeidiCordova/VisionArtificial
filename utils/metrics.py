# 📊 Métricas y estadísticas
#!/usr/bin/env python3
"""
metrics.py - Sistema de métricas y estadísticas
"""
import time
import json
from datetime import datetime

class MetricasDetector:
    def __init__(self, tipo_objeto="objeto"):
        self.tipo_objeto = tipo_objeto
        self.tiempo_inicio = time.time()
        self.total_detecciones = 0
        self.detecciones_rapidas = 0
        self.detecciones_lentas = 0
        self.total_frames = 0
        self.historial_fps = []
        self.historial_velocidad = []
        
    def registrar_deteccion(self, es_rapida=True):
        """Registrar una nueva detección"""
        self.total_detecciones += 1
        if es_rapida:
            self.detecciones_rapidas += 1
        else:
            self.detecciones_lentas += 1
    
    def registrar_frame(self):
        """Registrar un frame procesado"""
        self.total_frames += 1
    
    def calcular_fps_actual(self):
        """Calcular FPS actual"""
        tiempo_transcurrido = time.time() - self.tiempo_inicio
        if tiempo_transcurrido > 0:
            fps = self.total_frames / tiempo_transcurrido
            self.historial_fps.append(fps)
            return fps
        return 0
    
    def calcular_velocidad_deteccion(self):
        """Calcular velocidad de detección (objetos/segundo)"""
        tiempo_transcurrido = time.time() - self.tiempo_inicio
        if tiempo_transcurrido > 0:
            velocidad = self.total_detecciones / tiempo_transcurrido
            self.historial_velocidad.append(velocidad)
            return velocidad
        return 0
    
    def obtener_resumen(self):
        """Obtener resumen completo de métricas"""
        tiempo_total = time.time() - self.tiempo_inicio
        fps_promedio = sum(self.historial_fps) / len(self.historial_fps) if self.historial_fps else 0
        velocidad_promedio = sum(self.historial_velocidad) / len(self.historial_velocidad) if self.historial_velocidad else 0
        
        return {
            "tipo_objeto": self.tipo_objeto,
            "tiempo_total_segundos": tiempo_total,
            "total_detecciones": self.total_detecciones,
            "detecciones_rapidas": self.detecciones_rapidas,
            "detecciones_lentas": self.detecciones_lentas,
            "total_frames": self.total_frames,
            "fps_promedio": fps_promedio,
            "velocidad_promedio": velocidad_promedio,
            "eficiencia": (self.total_detecciones / self.total_frames * 100) if self.total_frames > 0 else 0
        }
    
    def guardar_metricas(self, archivo=None):
        """Guardar métricas en archivo JSON"""
        if archivo is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            archivo = f"metricas_{self.tipo_objeto}_{timestamp}.json"
        
        try:
            with open(archivo, 'w') as f:
                json.dump(self.obtener_resumen(), f, indent=2)
            print(f"📊 Métricas guardadas en: {archivo}")
        except Exception as e:
            print(f"❌ Error guardando métricas: {e}")
    
    def imprimir_resumen(self):
        """Imprimir resumen en consola"""
        resumen = self.obtener_resumen()
        print(f"\n📊 RESUMEN DE MÉTRICAS - {self.tipo_objeto.upper()}")
        print("=" * 50)
        print(f"⏱️  Tiempo total: {resumen['tiempo_total_segundos']:.1f}s")
        print(f"🎯 Total detecciones: {resumen['total_detecciones']}")
        print(f"⚡ Rápidas: {resumen['detecciones_rapidas']} | 🐌 Lentas: {resumen['detecciones_lentas']}")
        print(f"📹 Frames procesados: {resumen['total_frames']}")
        print(f"📊 FPS promedio: {resumen['fps_promedio']:.1f}")
        print(f"🔥 Velocidad promedio: {resumen['velocidad_promedio']:.2f} {self.tipo_objeto}s/seg")
        print(f"💪 Eficiencia: {resumen['eficiencia']:.2f}%")
