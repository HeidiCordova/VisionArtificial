#!/usr/bin/env python3
"""
yolo_detector.py - Detector genérico con YOLOv8
Usa un modelo entrenado para detectar objetos en un stream RTSP.
"""

import cv2
import time
from ultralytics import YOLO
from .base_detector import BaseDetector
from .rtsp_manager import RTSPManager

class YOLODetector(BaseDetector):
    def __init__(self, modelo="yolov8n.pt", url_rtsp=None):
        super().__init__("yolo_detector")
        # Cargar modelo YOLO
        print(f"📦 Cargando modelo YOLOv8: {modelo}")
        self.modelo = YOLO(modelo)

        # Conexión RTSP
        self.url_rtsp = url_rtsp or "rtsp://Mentor2025:123456@192.168.100.27:554/stream2"
        self.rtsp_manager = RTSPManager(self.url_rtsp)

        # Etiquetas que YOLO conoce (COCO por defecto si usas yolov8n.pt)
        self.labels = self.modelo.names

    def get_tipo_objeto(self):
        return "objetos"   # genérico, porque YOLO detecta varios

    def get_emoji(self):
        return "🧩"

    def ejecutar(self):
        print("🤖 MENTOR DETECTOR YOLOv8")
        print("=" * 60)
        print(f"📡 {self.url_rtsp}")
        print("⚡ Detectando objetos con YOLOv8")

        if not self.rtsp_manager.conectar():
            self.release_lock()
            return

        print("✅ CONECTADO - MODO DETECCIÓN YOLOv8")
        window_name = "Mentor YOLOv8 - Detección"
        cv2.namedWindow(window_name, cv2.WINDOW_AUTOSIZE)

        try:
            while True:
                ret, frame = self.rtsp_manager.leer_frame()
                if not ret:
                    continue

                self.frame_count += 1
                results = self.modelo(frame, verbose=False)  # detección

                # Dibujar resultados
                frame_display = results[0].plot()  # OpenCV BGR con bounding boxes

                # Contar detecciones
                for r in results[0].boxes:
                    clase_id = int(r.cls[0])
                    conf = float(r.conf[0])
                    etiqueta = self.labels.get(clase_id, str(clase_id))
                    if conf > 0.5:  # umbral de confianza
                        self.contador_objetos += 1
                        print(f"✅ Detectado: {etiqueta} ({conf:.2f})")

                        # Publicar a MQTT
                        self._publicar_deteccion_mqtt()

                # Mostrar
                cv2.imshow(window_name, frame_display)

                # Controles
                key = cv2.waitKey(1) & 0xFF
                if key in [ord('q'), ord('Q'), 27]:
                    break
                elif key in [ord('r'), ord('R')]:
                    self.resetear_sistema()
                elif key in [ord('v'), ord('V')]:
                    self.mostrar_visual = not self.mostrar_visual
                    print(f"👁️ Visual: {'ON' if self.mostrar_visual else 'OFF'}")

        except KeyboardInterrupt:
            print("\n🛑 Interrumpido")
        finally:
            self.rtsp_manager.liberar()
            cv2.destroyAllWindows()
            self.release_lock()
            self.imprimir_resumen()
