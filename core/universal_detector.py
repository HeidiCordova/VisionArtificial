#!/usr/bin/env python3
"""
universal_detector.py - Detector universal que utiliza cualquier modelo de IA
Hereda de BaseDetector y utiliza UniversalModelManager para IA
"""
import cv2
import time
import json
import os
from typing import List, Dict, Any, Optional
from pathlib import Path

from .base_detector import BaseDetector
from .rtsp_manager import RTSPManager
from .model_manager import UniversalModelManager
from ..interfaces import Detection

class UniversalDetector(BaseDetector):
    """Detector universal que soporta cualquier modelo de IA"""
    
    def __init__(self, model_path: str = None, config_path: str = None):
        super().__init__("universal_detector")
        
        # Configuración
        self.model_path = model_path
        self.config_path = config_path or "config/models_config.json"
        
        # Manager de modelos IA
        self.model_manager = None
        
        # Configuración específica
        self.ai_config = self._load_ai_config()
        
        # RTSP Manager
        self.url_rtsp = self.ai_config.get('rtsp_url', "rtsp://Mentor2025:123456@192.168.100.27:554/stream2")
        self.rtsp_manager = RTSPManager(self.url_rtsp)
        
        # Parámetros específicos para IA
        self.confidence_threshold = self.ai_config.get('confidence_threshold', 0.5)
        self.max_detections = self.ai_config.get('max_detections', 100)
        self.target_classes = self.ai_config.get('target_classes', [])
        
        # Control de detecciones
        self.detecciones_frame_actual = []
        self.tiempo_ultima_deteccion = 0
        self.cooldown_deteccion = 0.5  # Evitar conteos múltiples
        
        # Hot-swapping
        self.enable_hotswap = True
        self.models_queue = []  # Cola de modelos para cambiar
        
        # Estadísticas específicas IA
        self.stats_ia = {
            'detecciones_ia': 0,
            'modelos_cambiados': 0,
            'tiempo_inferencia_promedio': 0,
            'tiempos_inferencia': []
        }
        
        print(f"🤖 DETECTOR UNIVERSAL INICIALIZADO")
        print(f"📁 Modelo: {model_path}")
        print(f"⚙️  Config: {self.config_path}")
    
    def _load_ai_config(self) -> Dict[str, Any]:
        """Cargar configuración específica de IA"""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                print(f"✅ Configuración IA cargada: {self.config_path}")
                return config
            else:
                print(f"⚠️  Archivo de config no encontrado: {self.config_path}")
                return self._get_default_ai_config()
        except Exception as e:
            print(f"❌ Error cargando config IA: {e}")
            return self._get_default_ai_config()
    
    def _get_default_ai_config(self) -> Dict[str, Any]:
        """Configuración por defecto para IA"""
        return {
            "confidence_threshold": 0.5,
            "max_detections": 100,
            "target_classes": [],
            "enable_gpu": True,
            "warm_up_on_load": True,
            "rtsp_url": "rtsp://Mentor2025:123456@192.168.100.27:554/stream2",
            "zona_detection": {
                "use_zone": True,
                "x_offset": 40,
                "y_margin": 120
            }
        }
    
    def inicializar_modelo(self) -> bool:
        """Inicializar el modelo de IA"""
        try:
            print(f"🤖 Inicializando modelo de IA...")
            
            # Crear manager de modelos
            self.model_manager = UniversalModelManager(self.ai_config)
            
            # Cargar modelo inicial si se especificó
            if self.model_path:
                if not self.model_manager.load_model(self.model_path, self.ai_config):
                    print(f"❌ Error cargando modelo inicial: {self.model_path}")
                    return False
                
                print(f"✅ Modelo inicial cargado: {self.model_path}")
                
                # Mostrar información del modelo
                model_info = self.model_manager.get_model_info()
                if model_info:
                    print(f"📊 Tipo: {model_info['model_type']} | Framework: {model_info['framework']}")
                    print(f"🎯 Clases: {model_info['classes_count']} disponibles")
                
                return True
            else:
                print(f"⚠️  No se especificó modelo inicial")
                return True
                
        except Exception as e:
            print(f"❌ Error inicializando modelo: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def get_tipo_objeto(self):
        """Tipo de objeto dinámico basado en el modelo"""
        if self.model_manager and self.model_manager.is_model_loaded():
            model_info = self.model_manager.get_model_info()
            if model_info:
                return f"ia_{model_info['model_type']}"
        return "universal"
    
    def get_emoji(self):
        return "🤖"
    
    def detectar_objetos_ia(self, frame) -> List[Detection]:
        """Detectar objetos usando IA"""
        if not self.model_manager or not self.model_manager.is_model_loaded():
            return []
        
        try:
            start_time = time.time()
            
            # Realizar predicción
            detections = self.model_manager.predict(
                frame, 
                confidence_threshold=self.confidence_threshold,
                max_detections=self.max_detections
            )
            
            # Filtrar por clases objetivo si están definidas
            if self.target_classes:
                detections = [d for d in detections if d.class_name in self.target_classes]
            
            # Filtrar por zona de conteo si está configurada
            if self.ai_config.get('zona_detection', {}).get('use_zone', True):
                detections = self._filtrar_por_zona(detections)
            
            # Actualizar estadísticas
            inference_time = time.time() - start_time
            self.stats_ia['tiempos_inferencia'].append(inference_time)
            if len(self.stats_ia['tiempos_inferencia']) > 100:
                self.stats_ia['tiempos_inferencia'] = self.stats_ia['tiempos_inferencia'][-100:]
            
            self.stats_ia['tiempo_inferencia_promedio'] = sum(self.stats_ia['tiempos_inferencia']) / len(self.stats_ia['tiempos_inferencia'])
            
            return detections
            
        except Exception as e:
            print(f"❌ Error en detección IA: {e}")
            return []
    
    def _filtrar_por_zona(self, detections: List[Detection]) -> List[Detection]:
        """Filtrar detecciones por zona de conteo"""
        if not self.linea_x:
            return detections
        
        detections_en_zona = []
        
        for detection in detections:
            x_center = detection.center_x
            
            # Verificar si está en la zona de conteo
            if (self.zona_conteo['x_start'] <= x_center <= self.zona_conteo['x_end'] and
                self.zona_conteo['y_start'] <= detection.center_y <= self.zona_conteo['y_end']):
                detections_en_zona.append(detection)
        
        return detections_en_zona
    
    def verificar_cruce_linea_ia(self, frame) -> bool:
        """Verificación de cruce usando detecciones de IA"""
        tiempo_actual = time.time()
        
        # Obtener detecciones IA
        detections = self.detectar_objetos_ia(frame)
        self.detecciones_frame_actual = detections
        
        # Verificar si hay detecciones válidas
        if not detections:
            return False
        
        # Evitar conteos múltiples con cooldown
        if tiempo_actual - self.tiempo_ultima_deteccion < self.cooldown_deteccion:
            return False
        
        # Contar objetos que cruzan o están en la zona
        objetos_detectados = 0
        
        for detection in detections:
            # Verificar si el objeto está cerca de la línea virtual
            distancia_a_linea = abs(detection.center_x - self.linea_x)
            
            if distancia_a_linea <= 30:  # Zona de tolerancia
                objetos_detectados += 1
        
        # Si hay objetos detectados, incrementar contador
        if objetos_detectados > 0:
            objetos_nuevos = min(objetos_detectados, 5)  # Máximo 5 por frame para evitar spam
            
            self.contador_objetos += objetos_nuevos
            self.stats_ia['detecciones_ia'] += objetos_nuevos
            self.tiempo_ultima_deteccion = tiempo_actual
            
            print(f"🤖 IA DETECTÓ {objetos_nuevos} objeto(s) - Total: {self.contador_objetos}")
            
            # Publicar a MQTT
            for i in range(objetos_nuevos):
                self._publicar_deteccion_mqtt()
            
            return True
        
        return False
    
    def dibujar_interfaz_ia(self, frame):
        """Interfaz visual específica para IA"""
        frame_display = self.dibujar_interfaz_base(frame)
        
        # Dibujar detecciones IA
        for detection in self.detecciones_frame_actual:
            x1, y1, x2, y2 = detection.bbox
            
            # Color según confianza
            confidence = detection.confidence
            if confidence > 0.8:
                color = (0, 255, 0)  # Verde alto
            elif confidence > 0.6:
                color = (0, 255, 255)  # Amarillo medio
            else:
                color = (0, 165, 255)  # Naranja bajo
            
            # Dibujar bounding box
            cv2.rectangle(frame_display, (x1, y1), (x2, y2), color, 2)
            
            # Etiqueta
            label = f"{detection.class_name}: {confidence:.2f}"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0]
            
            # Fondo de etiqueta
            cv2.rectangle(frame_display, (x1, y1 - label_size[1] - 10),
                         (x1 + label_size[0], y1), color, -1)
            
            # Texto de etiqueta
            cv2.putText(frame_display, label, (x1, y1 - 5),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
            
            # Punto central
            cv2.circle(frame_display, (detection.center_x, detection.center_y), 3, color, -1)
        
        # Panel de información IA
        self._dibujar_panel_ia(frame_display)
        
        return frame_display
    
    def _dibujar_panel_ia(self, frame_display):
        """Dibujar panel de información específica de IA"""
        y_start = 90
        
        # Panel de fondo
        cv2.rectangle(frame_display, (10, y_start), (450, y_start + 120), (0, 0, 0), -1)
        
        # Información del modelo
        if self.model_manager and self.model_manager.is_model_loaded():
            model_info = self.model_manager.get_model_info()
            if model_info:
                # Tipo de modelo
                cv2.putText(frame_display, f"Modelo: {model_info['model_type'].upper()}", 
                           (20, y_start + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1)
                
                # Framework
                cv2.putText(frame_display, f"Framework: {model_info['framework']}", 
                           (20, y_start + 45), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                
                # Número de detecciones actuales
                cv2.putText(frame_display, f"Detecciones: {len(self.detecciones_frame_actual)}", 
                           (20, y_start + 65), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
                
                # Confianza
                cv2.putText(frame_display, f"Confianza: {self.confidence_threshold:.2f}", 
                           (20, y_start + 85), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)
                
                # Tiempo de inferencia
                if self.stats_ia['tiempo_inferencia_promedio'] > 0:
                    fps_ia = 1.0 / self.stats_ia['tiempo_inferencia_promedio']
                    cv2.putText(frame_display, f"FPS IA: {fps_ia:.1f}", 
                               (20, y_start + 105), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        else:
            cv2.putText(frame_display, "❌ Sin modelo cargado", 
                       (20, y_start + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 1)
        
        # Instrucciones de hot-swap
        if self.enable_hotswap:
            cv2.putText(frame_display, "M: Cambiar modelo | I: Info", 
                       (250, y_start + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)
    
    def manejar_hotswap(self, key):
        """Manejar cambio de modelo en tiempo real"""
        if key == ord('m') or key == ord('M'):
            self._mostrar_menu_modelos()
        elif key == ord('i') or key == ord('I'):
            self._mostrar_info_modelo()
        elif key >= ord('1') and key <= ord('9'):
            # Cambiar umbral de confianza
            nuevo_threshold = (key - ord('0')) / 10.0
            self.confidence_threshold = nuevo_threshold
            print(f"🎯 Umbral de confianza cambiado a: {nuevo_threshold}")
    
    def _mostrar_menu_modelos(self):
        """Mostrar menú para cambiar modelo"""
        print("\n" + "="*50)
        print("🔄 CAMBIO DE MODELO EN TIEMPO REAL")
        print("="*50)
        
        # Buscar modelos disponibles
        models_dir = Path("models")
        available_models = []
        
        if models_dir.exists():
            for subdir in models_dir.iterdir():
                if subdir.is_dir():
                    for model_file in subdir.rglob("*"):
                        if model_file.suffix in ['.pt', '.onnx', '.h5', '.pb', '.pth']:
                            available_models.append(str(model_file))
        
        if available_models:
            print("Modelos disponibles:")
            for i, model in enumerate(available_models[:10], 1):  # Máximo 10
                print(f"{i}. {model}")
            
            try:
                choice = input("Selecciona modelo (número) o Enter para cancelar: ").strip()
                if choice and choice.isdigit():
                    idx = int(choice) - 1
                    if 0 <= idx < len(available_models):
                        nuevo_modelo = available_models[idx]
                        print(f"🔄 Cambiando a: {nuevo_modelo}")
                        
                        if self.model_manager.switch_model(nuevo_modelo):
                            self.stats_ia['modelos_cambiados'] += 1
                            print(f"✅ Modelo cambiado exitosamente")
                        else:
                            print(f"❌ Error cambiando modelo")
            except:
                print("❌ Entrada inválida")
        else:
            print("❌ No se encontraron modelos en directorio 'models/'")
        
        print("="*50 + "\n")
    
    def _mostrar_info_modelo(self):
        """Mostrar información detallada del modelo actual"""
        print("\n" + "="*50)
        print("📊 INFORMACIÓN DEL MODELO ACTUAL")
        print("="*50)
        
        if self.model_manager and self.model_manager.is_model_loaded():
            model_info = self.model_manager.get_model_info()
            stats = self.model_manager.get_statistics()
            
            if model_info:
                print(f"📁 Archivo: {model_info['file_path']}")
                print(f"🤖 Tipo: {model_info['model_type']}")
                print(f"⚙️  Framework: {model_info['framework']}")
                print(f"📊 Clases: {model_info['classes_count']}")
                print(f"⏱️  Tiempo de carga: {model_info['load_time']:.2f}s")
                
                if model_info['classes']:
                    print(f"🎯 Clases ejemplo: {', '.join(model_info['classes'][:5])}")
                
                print(f"\n📈 ESTADÍSTICAS:")
                print(f"   Predicciones totales: {stats['total_predictions']}")
                print(f"   Modelos cargados: {stats['models_loaded']}")
                print(f"   Hot-swaps: {stats['hot_swaps']}")
                print(f"   FPS IA promedio: {1.0/self.stats_ia['tiempo_inferencia_promedio']:.1f}" if self.stats_ia['tiempo_inferencia_promedio'] > 0 else "   FPS IA: N/A")
        else:
            print("❌ No hay modelo cargado")
        
        print("="*50 + "\n")
    
    def ejecutar(self):
        """Método principal de ejecución del detector universal"""
        print("🤖 MENTOR DETECTOR UNIVERSAL DE IA")
        print("=" * 60)
        print(f"📡 {self.url_rtsp}")
        print("🧠 INTELIGENCIA ARTIFICIAL ADAPTATIVA")
        print("🔄 HOT-SWAPPING HABILITADO")
        print("🔒 INSTANCIA ÚNICA ACTIVA")
        
        # Inicializar modelo de IA
        if not self.inicializar_modelo():
            print("❌ Error inicializando IA - Ejecutando sin modelo")
        
        # Conectar RTSP
        if not self.rtsp_manager.conectar():
            self.release_lock()
            return
        
        print("✅ CONECTADO - MODO DETECCIÓN IA")
        print("📺 Controles:")
        print("   V: toggle visual | R: reset | Q/ESC: salir")
        print("   M: cambiar modelo | I: info modelo | 1-9: umbral confianza")
        
        window_name = "Mentor Universal - Detección IA"
        cv2.namedWindow(window_name, cv2.WINDOW_AUTOSIZE)
        
        ultimo_log = time.time()
        
        try:
            while True:
                ret, frame = self.rtsp_manager.leer_frame()
                
                if not ret:
                    continue
                
                self.frame_count += 1
                tiempo_actual = time.time()
                
                # Configurar zona de conteo
                self.configurar_zona(frame)
                
                # Detección con IA si está disponible
                if self.model_manager and self.model_manager.is_model_loaded():
                    self.verificar_cruce_linea_ia(frame)
                else:
                    # Fallback a detección clásica si no hay modelo IA
                    self.verificar_cruce_linea(frame)
                
                # Interfaz visual
                if self.model_manager and self.model_manager.is_model_loaded():
                    frame_display = self.dibujar_interfaz_ia(frame)
                else:
                    frame_display = self.dibujar_interfaz_base(frame)
                
                cv2.imshow(window_name, frame_display)
                
                # Log periódico
                if tiempo_actual - ultimo_log > 5.0:
                    fps = self.frame_count / (tiempo_actual - self.tiempo_inicio)
                    velocidad = self.contador_objetos / (tiempo_actual - self.tiempo_inicio)
                    
                    print(f"📊 Frame {self.frame_count} | FPS: {fps:.1f} | "
                          f"Objetos: {self.contador_objetos} | "
                          f"Velocidad: {velocidad:.2f} obj/seg")
                    
                    if self.model_manager and self.model_manager.is_model_loaded():
                        fps_ia = 1.0 / self.stats_ia['tiempo_inferencia_promedio'] if self.stats_ia['tiempo_inferencia_promedio'] > 0 else 0
                        print(f"🤖 IA - FPS: {fps_ia:.1f} | "
                              f"Detecciones IA: {self.stats_ia['detecciones_ia']} | "
                              f"Hot-swaps: {self.stats_ia['modelos_cambiados']}")
                    
                    ultimo_log = tiempo_actual
                
                # Controles
                if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                    break
                
                key = cv2.waitKey(1) & 0xFF
                if key in [ord('q'), ord('Q'), 27]:
                    break
                elif key == ord('v') or key == ord('V'):
                    self.mostrar_visual = not self.mostrar_visual
                    print(f"👁️  Visual: {'ON' if self.mostrar_visual else 'OFF'}")
                elif key == ord('r') or key == ord('R'):
                    self.resetear_sistema()
                elif key == ord('t') or key == ord('T'):
                    self.contador_objetos += 1
                    print(f"🧪 Test manual - Objeto #{self.contador_objetos}")
                    self._publicar_deteccion_mqtt()
                else:
                    # Manejar controles de hot-swap
                    self.manejar_hotswap(key)
                    
        except KeyboardInterrupt:
            print("\n🛑 Interrumpido")
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            # Cleanup
            if self.model_manager:
                self.model_manager.unload_current_model()
            
            self.rtsp_manager.liberar()
            cv2.destroyAllWindows()
            self.release_lock()
            self.imprimir_resumen()
    
    def imprimir_resumen(self):
        """Imprimir resumen final con estadísticas de IA"""
        tiempo_total = time.time() - self.tiempo_inicio
        if tiempo_total > 0:
            print(f"\n✅ RESUMEN {self.get_tipo_objeto().upper()}:")
            print(f"   🤖 TOTAL: {self.contador_objetos}")
            print(f"   ⚡ Velocidad: {self.contador_objetos/tiempo_total:.2f} obj/seg")
            print(f"   📊 FPS promedio: {self.frame_count/tiempo_total:.1f}")
            
            if self.stats_ia['detecciones_ia'] > 0:
                print(f"   🧠 Detecciones IA: {self.stats_ia['detecciones_ia']}")
                print(f"   🔄 Modelos cambiados: {self.stats_ia['modelos_cambiados']}")
                
                if self.stats_ia['tiempo_inferencia_promedio'] > 0:
                    fps_ia = 1.0 / self.stats_ia['tiempo_inferencia_promedio']
                    print(f"   🎯 FPS IA: {fps_ia:.1f}")
            
            print(f"   🎯 Método: Inteligencia Artificial + Computer Vision")

def main():
    """Función principal para pruebas"""
    import sys
    
    if len(sys.argv) > 1:
        model_path = sys.argv[1]
        config_path = sys.argv[2] if len(sys.argv) > 2 else None
        
        detector = UniversalDetector(model_path, config_path)
        detector.ejecutar()
    else:
        print("Uso: python universal_detector.py <modelo_path> [config_path]")
        print("Ejemplo: python universal_detector.py models/yolo/detector.pt config/models_config.json")

if __name__ == "__main__":
    main()