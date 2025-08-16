# 📦 Detector de cajas (40x20x28cm)
#!/usr/bin/env python3
"""
box_detector.py - Detector específico para cajas
Optimizado para cajas de 40cm largo x 20cm profundidad x 28cm ancho
"""
import cv2
import time
from .base_detector import BaseDetector
from .rtsp_manager import RTSPManager

class BoxDetector(BaseDetector):
    def __init__(self):
        super().__init__("box_detector")
        
        # Configuración específica para cajas
        self.url_rtsp = "rtsp://Mentor2025:123456@192.168.100.27:554/stream2"
        self.rtsp_manager = RTSPManager(self.url_rtsp)
        
        # Parámetros específicos para cajas (más grandes y lentas)
        # Dimensiones de referencia: 40cm largo x 20cm profundidad x 28cm ancho
        self.umbral_diferencia = 25  # Menos sensible que botellas
        self.area_minima_cambio = 2500  # Área más grande para cajas
        self.area_objeto_presente = 1200  # Mayor área mínima
        self.tiempo_anti_rebote = 0.15  # Más tiempo entre detecciones
        
        # Configuración específica para el tamaño de cajas
        self.zona_ancho_caja = 80  # Zona más ancha para cajas grandes
        self.zona_altura_offset = 80  # Offset diferente para cajas
    
    def get_tipo_objeto(self):
        return "cajas"  # Para compatibilidad con Node-RED
    
    def get_emoji(self):
        return "📦"
    
    def configurar_zona_cajas(self, frame):
        """Configuración específica para detección de cajas 40x20x28cm"""
        if self.linea_x is None:
            altura, ancho = frame.shape[:2]
            self.linea_x = ancho // 2
            
            # Zona más amplia para cajas grandes
            self.zona_conteo['x_start'] = self.linea_x - self.zona_ancho_caja
            self.zona_conteo['x_end'] = self.linea_x + self.zona_ancho_caja
            self.zona_conteo['y_start'] = 80  # Más baja para cajas
            self.zona_conteo['y_end'] = altura - self.zona_altura_offset
            
            print(f"📏 DETECTOR DE CAJAS configurado:")
            print(f"   🎯 Línea virtual: X = {self.linea_x}")
            print(f"   📦 Zona cajas (40x20x28cm): X({self.zona_conteo['x_start']}-{self.zona_conteo['x_end']}) Y({self.zona_conteo['y_start']}-{self.zona_conteo['y_end']})")
            print(f"   📏 Zona ancho: {self.zona_ancho_caja * 2} píxeles")
    
    def detectar_cambios_cajas(self, frame_actual):
        """Detección optimizada para cajas más grandes y lentas"""
        if self.frame_anterior is None:
            self.frame_anterior = cv2.cvtColor(frame_actual, cv2.COLOR_BGR2GRAY)
            return False, 0, False
        
        gray_actual = cv2.cvtColor(frame_actual, cv2.COLOR_BGR2GRAY)
        
        # Aplicar filtro Gaussiano para reducir ruido (importante para objetos grandes)
        gray_actual = cv2.GaussianBlur(gray_actual, (5, 5), 0)
        frame_anterior_blur = cv2.GaussianBlur(self.frame_anterior, (5, 5), 0)
        
        # Calcular diferencia
        diferencia = cv2.absdiff(frame_anterior_blur, gray_actual)
        _, thresh = cv2.threshold(diferencia, self.umbral_diferencia, 255, cv2.THRESH_BINARY)
        
        # Morfología para conectar áreas de la caja
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
        
        # Extraer zona de conteo
        zona = thresh[self.zona_conteo['y_start']:self.zona_conteo['y_end'],
                     self.zona_conteo['x_start']:self.zona_conteo['x_end']]
        
        area_cambio = cv2.countNonZero(zona)
        
        # Verificar presencia de objeto (caja completa)
        zona_actual = gray_actual[self.zona_conteo['y_start']:self.zona_conteo['y_end'],
                                 self.zona_conteo['x_start']:self.zona_conteo['x_end']]
        zona_anterior = self.frame_anterior[self.zona_conteo['y_start']:self.zona_conteo['y_end'],
                                           self.zona_conteo['x_start']:self.zona_conteo['x_end']]
        
        diferencia_total = cv2.absdiff(zona_actual, zona_anterior)
        _, thresh_diferencia = cv2.threshold(diferencia_total, 15, 255, cv2.THRESH_BINARY)
        area_diferencia_total = cv2.countNonZero(thresh_diferencia)
        
        self.frame_anterior = gray_actual.copy()
        
        cambio_significativo = area_cambio > self.area_minima_cambio
        objeto_presente = area_diferencia_total > self.area_objeto_presente
        
        return cambio_significativo, area_cambio, objeto_presente
    
    def verificar_cruce_caja(self, frame):
        """Verificación adaptativa específica para cajas"""
        tiempo_actual = time.time()
        hay_cambio, area_cambio, objeto_presente = self.detectar_cambios_cajas(frame)
        
        # Las cajas tienden a ser más lentas, priorizamos detección temporal
        if objeto_presente:
            if not self.objeto_en_zona:
                self.objeto_en_zona = True
                self.tiempo_objeto_entrada = tiempo_actual
                print(f"📦 CAJA detectada entrando en zona")
            else:
                tiempo_en_zona = tiempo_actual - self.tiempo_objeto_entrada
                
                # Para cajas: menor tiempo de espera pero mayor anti-rebote
                if (tiempo_en_zona > 0.4 and 
                    tiempo_actual - self.tiempo_ultimo_conteo > 1.0):
                    
                    self.contador_objetos += 1
                    self.tiempo_ultimo_conteo = tiempo_actual
                    self.objeto_en_zona = False
                    
                    print(f"📦 CAJA #{self.contador_objetos} DETECTADA!")
                    print(f"   📊 Tiempo en zona: {tiempo_en_zona:.2f}s")
                    print(f"   📏 Área detección: {area_cambio} píxeles")
                    print(f"   📦 Tipo: CAJA 40x20x28cm")
                    return True
        else:
            # Cajas rápidas (poco común pero posible)
            if hay_cambio and tiempo_actual - self.tiempo_ultimo_conteo > self.tiempo_anti_rebote:
                self.contador_objetos += 1
                self.tiempo_ultimo_conteo = tiempo_actual
                self.objeto_en_zona = False
                
                print(f"🚀 CAJA RÁPIDA #{self.contador_objetos} DETECTADA!")
                print(f"   📊 Área de cambio: {area_cambio} píxeles")
                print(f"   ⚡ Tipo: MOVIMIENTO RÁPIDO")
                return True
            
            # Reset estado si no hay objeto
            if self.objeto_en_zona:
                print(f"📤 CAJA salió de zona sin contar")
                self.objeto_en_zona = False
        
        return False
    
    def dibujar_interfaz_cajas(self, frame):
        """Interfaz visual específica para cajas"""
        if not self.mostrar_visual:
            return frame
        
        frame_display = frame.copy()
        
        # Línea virtual (más gruesa para cajas)
        cv2.line(frame_display, (self.linea_x, 0), 
                (self.linea_x, frame_display.shape[0]), (0, 255, 255), 4)
        
        # Zona de conteo (color diferente para cajas)
        cv2.rectangle(frame_display,
                     (self.zona_conteo['x_start'], self.zona_conteo['y_start']),
                     (self.zona_conteo['x_end'], self.zona_conteo['y_end']),
                     (255, 165, 0), 3)  # Color naranja para cajas
        
        # Panel específico para cajas
        cv2.rectangle(frame_display, (10, 10), (450, 100), (0, 0, 0), -1)
        cv2.putText(frame_display, f"CAJAS: {self.contador_objetos}", 
                   (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
        cv2.putText(frame_display, "40x20x28cm", 
                   (20, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 165, 0), 2)
        
        # Estado específico del sistema
        tiempo_desde_ultimo = time.time() - self.tiempo_ultimo_conteo
        if tiempo_desde_ultimo < 1.5:
            cv2.putText(frame_display, "CAJA CONTADA!", (20, 85),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        elif self.objeto_en_zona:
            tiempo_en_zona = time.time() - self.tiempo_objeto_entrada
            cv2.putText(frame_display, f"CAJA EN ZONA: {tiempo_en_zona:.1f}s", (20, 85),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
        else:
            cv2.putText(frame_display, "ESPERANDO CAJAS...", (20, 85),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        
        # Etiquetas específicas
        cv2.putText(frame_display, "LINEA CAJAS", (self.linea_x + 5, 25),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.putText(frame_display, "ZONA CAJAS", (self.zona_conteo['x_start'], self.zona_conteo['y_start'] - 10),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 165, 0), 2)
        
        return frame_display
    
    def ejecutar(self):
        print("📦 MENTOR DETECTOR DE CAJAS")
        print("=" * 60)
        print(f"📡 {self.url_rtsp}")
        print("📦 OPTIMIZADO PARA CAJAS: 40cm x 20cm x 28cm")
        print("⚡ ADAPTATIVO: Detección temporal prioritaria")
        print("🔒 INSTANCIA ÚNICA ACTIVA")
        
        if not self.rtsp_manager.conectar():
            self.release_lock()
            return
        
        print("✅ CONECTADO - MODO DETECCIÓN CAJAS")
        print("📺 V: toggle visual | R: reset | Q/ESC: salir | T: test manual")
        
        window_name = "Mentor Cajas - Detección 40x20x28cm"
        cv2.namedWindow(window_name, cv2.WINDOW_AUTOSIZE)
        
        ultimo_log = time.time()
        
        try:
            while True:
                ret, frame = self.rtsp_manager.leer_frame()
                
                if not ret:
                    continue
                
                self.frame_count += 1
                tiempo_actual = time.time()
                
                # Configurar zona específica para cajas
                self.configurar_zona_cajas(frame)
                
                # Detección específica para cajas
                self.verificar_cruce_caja(frame)
                
                # Interfaz visual específica
                frame_display = self.dibujar_interfaz_cajas(frame)
                cv2.imshow(window_name, frame_display)
                
                # Log periódico
                if tiempo_actual - ultimo_log > 5.0:
                    fps = self.frame_count / (tiempo_actual - self.tiempo_inicio)
                    velocidad = self.contador_objetos / (tiempo_actual - self.tiempo_inicio)
                    
                    print(f"📊 Frame {self.frame_count} | FPS: {fps:.1f} | "
                          f"Cajas: {self.contador_objetos} | "
                          f"Velocidad: {velocidad:.2f} cajas/seg")
                    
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
                    print(f"🧪 Test manual - Caja #{self.contador_objetos}")
                    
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

def main():
    detector = BoxDetector()
    detector.ejecutar()

if __name__ == "__main__":
    main()
