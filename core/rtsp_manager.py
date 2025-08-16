# 📡 Manejo de stream RTSP
#!/usr/bin/env python3
"""
rtsp_manager.py - Manejador centralizado para conexiones RTSP
Gestiona la conexión, configuración y optimización del stream
"""
import cv2
import os
import time

class RTSPManager:
    def __init__(self, url_rtsp, buffer_size=1):
        self.url_rtsp = url_rtsp
        self.buffer_size = buffer_size
        self.cap = None
        self._configurar_opencv()
    
    def _configurar_opencv(self):
        """Configurar OpenCV para conexiones RTSP optimizadas"""
        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
            "rtsp_transport;udp|"
            "fflags;nobuffer+flush_packets|"
            "flags;low_delay|"
            "max_delay;0"
        )
    
    def conectar(self):
        """Establecer conexión RTSP"""
        print(f"📡 Conectando a: {self.url_rtsp}")
        
        self.cap = cv2.VideoCapture(self.url_rtsp, cv2.CAP_FFMPEG)
        
        if not self.cap.isOpened():
            print("❌ No se puede conectar al stream RTSP")
            return False
        
        # Configurar buffer
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, self.buffer_size)
        
        print("✅ CONECTADO al stream RTSP")
        return True
    
    def leer_frame(self):
        """Leer frame del stream"""
        if self.cap is None:
            return False, None
        
        ret, frame = self.cap.read()
        if not ret:
            print("⚠️  Frame perdido")
            time.sleep(0.001)
        
        return ret, frame
    
    def liberar(self):
        """Liberar recursos de la conexión"""
        if self.cap:
            self.cap.release()
            print("📡 Conexión RTSP liberada")
    
    def reconectar(self):
        """Reconectar en caso de pérdida de conexión"""
        print("🔄 Intentando reconectar...")
        self.liberar()
        time.sleep(1)
        return self.conectar()
    
    def obtener_dimensiones(self):
        """Obtener dimensiones del video"""
        if self.cap:
            width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            return width, height
        return None, None
    
    def obtener_fps(self):
        """Obtener FPS del stream"""
        if self.cap:
            return self.cap.get(cv2.CAP_PROP_FPS)
        return 0
