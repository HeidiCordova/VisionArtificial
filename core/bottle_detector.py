# 🍶 Detector botellas (código modularizado)
#!/usr/bin/env python3
"""
bottle_detector.py - Detector específico para botellas
Hereda de BaseDetector y añade lógica específica para botellas
"""
import cv2
import time
from .base_detector import BaseDetector
from .rtsp_manager import RTSPManager

class BottleDetector(BaseDetector):
    def __init__(self):
        super().__init__("bottle_detector")
        
        # Configuración específica para botellas
        self.url_rtsp = "rtsp://Mentor2025:123456@192.168.100.27:554/stream2"
        self.rtsp_manager = RTSPManager(self.url_rtsp)
        
        # Parámetros específicos para botellas (más pequeñas y rápidas)
        self.umbral_diferencia = 30
        self.area_minima_cambio = 1000
        self.area_objeto_presente = 500
        self.tiempo_anti_rebote = 0.1
    
    def get_tipo_objeto(self):
        return "botellas"  # Para compatibilidad con Node-RED
    
    def get_emoji(self):
        return "🍶"
    
    def configurar_zona_botellas(self, frame):
        """Configuración específica para detección de botellas"""
        if self.linea_x is None:
            altura, ancho = frame.shape[:2]
            self.linea_x = ancho // 2
            
            # Zona más estrecha para botellas
            self.zona_conteo['x_start'] = self.linea_x - 35
            self.zona_conteo['x_end'] = self.linea_x + 35
            self.zona_conteo['y_start'] = 120  # Más alta para botellas
            self.zona_conteo['y_end'] = altura - 120
            
            print(f"📏 DETECTOR DE BOTELLAS configurado:")
            print(f"   🎯 Línea virtual: X = {self.linea_x}")
            print(f"   🍶 Zona botellas: X({self.zona_conteo['x_start']}-{self.zona_conteo['x_end']}) Y({self.zona_conteo['y_start']}-{self.zona_conteo['y_end']})")
    
    def ejecutar(self):
        print("🍶 MENTOR DETECTOR DE BOTELLAS")
        print("=" * 60)
        print(f"📡 {self.url_rtsp}")
        print("⚡ ADAPTATIVO: Rápidos (cambio inmediato) + Lentos (presencia temporal)")
        print("🎯 Optimizado para BOTELLAS")
        print("🔒 INSTANCIA ÚNICA ACTIVA")
        
        if not self.rtsp_manager.conectar():
            self.release_lock()
            return
        
        print("✅ CONECTADO - MODO DETECCIÓN BOTELLAS")
        print("📺 V: toggle visual | R: reset | Q/ESC: salir | T: test manual")
        
        window_name = "Mentor Botellas - Detección Directa"
        cv2.namedWindow(window_name, cv2.WINDOW_AUTOSIZE)
        
        ultimo_log = time.time()
        
        try:
            while True:
                ret, frame = self.rtsp_manager.leer_frame()
                
                if not ret:
                    continue
                
                self.frame_count += 1
                tiempo_actual = time.time()
                
                # Configurar zona específica para botellas
                self.configurar_zona_botellas(frame)
                
                # Detección
                self.verificar_cruce_linea(frame)
                
                # Interfaz visual
                frame_display = self.dibujar_interfaz_base(frame)
                cv2.imshow(window_name, frame_display)
                
                # Log periódico
                if tiempo_actual - ultimo_log > 5.0:
                    fps = self.frame_count / (tiempo_actual - self.tiempo_inicio)
                    velocidad = self.contador_objetos / (tiempo_actual - self.tiempo_inicio)
                    
                    print(f"📊 Frame {self.frame_count} | FPS: {fps:.1f} | "
                          f"Botellas: {self.contador_objetos} | "
                          f"Velocidad: {velocidad:.2f} bot/seg")
                    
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
                    print(f"🧪 Test manual - Botella #{self.contador_objetos}")
                    
        except KeyboardInterrupt:
            print("\n🛑 Interrumpido")
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.rtsp_manager.liberar()
            cv2.destroyAllWindows()
            self.release_lock()
            self.imprimir_resumen()

# Mantener compatibilidad con código anterior
class MentorDetectorSimple(BottleDetector):
    """Alias para compatibilidad con código anterior"""
    pass

def main():
    detector = BottleDetector()
    detector.ejecutar()

if __name__ == "__main__":
    main()