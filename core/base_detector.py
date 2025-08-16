# 🏛️ Clase base común
#!/usr/bin/env python3
"""
base_detector.py - Clase base para todos los detectores
Contiene funcionalidad común para detección de objetos
"""
import cv2
import time
import numpy as np
import fcntl
import os
import sys
from abc import ABC, abstractmethod
from mqtt.mqtt_client import obtener_mqtt_publisher

class BaseDetector(ABC):
    def __init__(self, nombre_detector="detector"):
        # CONTROL DE INSTANCIA ÚNICA
        self.nombre_detector = nombre_detector
        self.lock_file = None
        if not self.check_single_instance():
            print(f"❌ Ya hay una instancia de {self.nombre_detector} ejecutándose!")
            sys.exit(1)
        
        # MQTT Publisher para Node-RED
        self.mqtt_publisher = obtener_mqtt_publisher()
        self.mqtt_habilitado = True  # Habilitado por defecto
        
        # Variables comunes
        self.frame_count = 0
        self.contador_objetos = 0
        self.linea_x = None
        self.frame_anterior = None
        self.tiempo_ultimo_conteo = 0
        self.tiempo_anti_rebote = 0.1
        
        # Estado para objetos lentos
        self.objeto_en_zona = False
        self.tiempo_objeto_entrada = 0
        
        # Métricas para MQTT
        self.detecciones_rapidas = 0
        self.detecciones_lentas = 0
        self.ultimo_envio_metricas = time.time()
        self.intervalo_metricas = 5.0  # Enviar métricas cada 5 segundos
        
        # Zona de conteo base
        self.zona_conteo = {
            'x_start': None,
            'x_end': None,
            'y_start': 100,
            'y_end': None
        }
        
        # Configuración base
        self.umbral_diferencia = 30
        self.area_minima_cambio = 1000
        self.area_objeto_presente = 500
        self.mostrar_visual = True
        self.tiempo_inicio = time.time()
        
        # Inicializar MQTT
        self._inicializar_mqtt()
    
    def _inicializar_mqtt(self):
        """Inicializar conexión MQTT"""
        try:
            print(f"📤 Conectando MQTT para {self.nombre_detector}...")
            if self.mqtt_publisher.conectar():
                self.mqtt_habilitado = True
                print(f"✅ MQTT conectado y habilitado para {self.nombre_detector}")
                # Enviar estado inicial
                try:
                    self.mqtt_publisher.publicar_estado("conectado", "Sistema de detección iniciado")
                except:
                    pass  # No fallar si no hay método de estado
            else:
                print(f"⚠️  MQTT no pudo conectar, manteniendo habilitado para reintentos")
                self.mqtt_habilitado = True  # Mantener habilitado para reintentos automáticos
        except Exception as e:
            print(f"⚠️  Error inicializando MQTT: {e}")
            print(f"📤 Manteniendo MQTT habilitado para reintentos automáticos")
            self.mqtt_habilitado = True  # Mantener habilitado
    
    def _publicar_deteccion_mqtt(self, area_cambio=None, es_rapida=True, tiempo_en_zona=None):
        """Publicar detección a MQTT/Node-RED"""
        if not self.mqtt_habilitado:
            return
        
        try:
            # Usar solo los parámetros que acepta el nuevo método simplificado
            self.mqtt_publisher.publicar_deteccion(
                tipo_objeto=self.get_tipo_objeto().lower(),
                contador=self.contador_objetos
            )
        except Exception as e:
            print(f"❌ Error publicando a MQTT: {e}")
            import traceback
            traceback.print_exc()
    
    def _publicar_metricas_mqtt(self):
        """Publicar métricas periódicas a MQTT"""
        if not self.mqtt_habilitado:
            return
        
        tiempo_actual = time.time()
        if tiempo_actual - self.ultimo_envio_metricas < self.intervalo_metricas:
            return
        
        try:
            tiempo_total = tiempo_actual - self.tiempo_inicio
            fps = self.frame_count / tiempo_total if tiempo_total > 0 else 0
            
            self.mqtt_publisher.publicar_metricas(
                tipo_objeto=self.get_tipo_objeto().lower(),
                fps=fps,
                total_frames=self.frame_count,
                tiempo_total=tiempo_total,
                detecciones_rapidas=self.detecciones_rapidas,
                detecciones_lentas=self.detecciones_lentas
            )
            
            self.ultimo_envio_metricas = tiempo_actual
        except Exception as e:
            print(f"❌ Error publicando métricas MQTT: {e}")
    
    def _publicar_reset_mqtt(self):
        """Publicar reset de contador a MQTT"""
        if not self.mqtt_habilitado:
            return
        
        try:
            self.mqtt_publisher.publicar_reset_contador(self.get_tipo_objeto().lower())
        except Exception as e:
            print(f"❌ Error publicando reset MQTT: {e}")
    
    def check_single_instance(self):
        """Control de instancia única por detector"""
        try:
            lock_path = f'/tmp/{self.nombre_detector}.lock'
            self.lock_file = open(lock_path, 'w')
            fcntl.lockf(self.lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except IOError:
            return False
    
    def release_lock(self):
        """Liberar lock de instancia única y desconectar MQTT"""
        # Desconectar MQTT
        if self.mqtt_habilitado:
            try:
                self.mqtt_publisher.desconectar()
            except Exception as e:
                print(f"⚠️  Error desconectando MQTT: {e}")
        
        # Liberar lock de archivo
        if self.lock_file:
            try:
                self.lock_file.close()
                lock_path = f'/tmp/{self.nombre_detector}.lock'
                os.unlink(lock_path)
            except:
                pass
    
    def configurar_zona(self, frame):
        """Configurar zona de conteo base"""
        if self.linea_x is None:
            altura, ancho = frame.shape[:2]
            self.linea_x = ancho // 2
            
            self.zona_conteo['x_start'] = self.linea_x - 40
            self.zona_conteo['x_end'] = self.linea_x + 40
            self.zona_conteo['y_end'] = altura - 100
            
            print(f"📏 {self.nombre_detector.upper()} configurado:")
            print(f"   🎯 Línea virtual: X = {self.linea_x}")
            print(f"   📦 Zona conteo: X({self.zona_conteo['x_start']}-{self.zona_conteo['x_end']}) Y({self.zona_conteo['y_start']}-{self.zona_conteo['y_end']})")
    
    def detectar_cambios_significativos(self, frame_actual):
        """Detecta cambios significativos entre frames en la zona de conteo"""
        if self.frame_anterior is None:
            self.frame_anterior = cv2.cvtColor(frame_actual, cv2.COLOR_BGR2GRAY)
            return False, 0, False
        
        gray_actual = cv2.cvtColor(frame_actual, cv2.COLOR_BGR2GRAY)
        diferencia = cv2.absdiff(self.frame_anterior, gray_actual)
        _, thresh = cv2.threshold(diferencia, self.umbral_diferencia, 255, cv2.THRESH_BINARY)
        
        # Extraer zona de conteo
        zona = thresh[self.zona_conteo['y_start']:self.zona_conteo['y_end'],
                     self.zona_conteo['x_start']:self.zona_conteo['x_end']]
        
        area_cambio = cv2.countNonZero(zona)
        
        # Verificar presencia de objeto
        zona_actual = gray_actual[self.zona_conteo['y_start']:self.zona_conteo['y_end'],
                                 self.zona_conteo['x_start']:self.zona_conteo['x_end']]
        zona_anterior = self.frame_anterior[self.zona_conteo['y_start']:self.zona_conteo['y_end'],
                                           self.zona_conteo['x_start']:self.zona_conteo['x_end']]
        
        diferencia_total = cv2.absdiff(zona_actual, zona_anterior)
        _, thresh_diferencia = cv2.threshold(diferencia_total, 20, 255, cv2.THRESH_BINARY)
        area_diferencia_total = cv2.countNonZero(thresh_diferencia)
        
        self.frame_anterior = gray_actual.copy()
        
        cambio_significativo = area_cambio > self.area_minima_cambio
        objeto_presente = area_diferencia_total > self.area_objeto_presente
        
        return cambio_significativo, area_cambio, objeto_presente
    
    def verificar_cruce_linea(self, frame):
        """Verificación adaptativa para diferentes velocidades de objetos"""
        tiempo_actual = time.time()
        hay_cambio, area_cambio, objeto_presente = self.detectar_cambios_significativos(frame)
        
        # Objetos rápidos
        if hay_cambio and tiempo_actual - self.tiempo_ultimo_conteo > self.tiempo_anti_rebote:
            self.contador_objetos += 1
            self.detecciones_rapidas += 1
            self.tiempo_ultimo_conteo = tiempo_actual
            self.objeto_en_zona = False
            self._log_deteccion_rapida(area_cambio)
            
            # 📤 PUBLICAR A MQTT/NODE-RED
            self._publicar_deteccion_mqtt(area_cambio=area_cambio, es_rapida=True)
            
            return True
        
        # Objetos lentos
        if objeto_presente:
            if not self.objeto_en_zona:
                self.objeto_en_zona = True
                self.tiempo_objeto_entrada = tiempo_actual
                print(f"🐌 {self.get_tipo_objeto()} LENTO detectado entrando en zona")
            else:
                tiempo_en_zona = tiempo_actual - self.tiempo_objeto_entrada
                if (tiempo_en_zona > 0.3 and 
                    tiempo_actual - self.tiempo_ultimo_conteo > 0.8):
                    
                    self.contador_objetos += 1
                    self.detecciones_lentas += 1
                    self.tiempo_ultimo_conteo = tiempo_actual
                    self.objeto_en_zona = False
                    self._log_deteccion_lenta(tiempo_en_zona)
                    
                    # 📤 PUBLICAR A MQTT/NODE-RED
                    self._publicar_deteccion_mqtt(
                        area_cambio=area_cambio, 
                        es_rapida=False, 
                        tiempo_en_zona=tiempo_en_zona
                    )
                    
                    return True
        else:
            if self.objeto_en_zona:
                print(f"📤 {self.get_tipo_objeto()} salió de zona sin contar")
                self.objeto_en_zona = False
        
        # Enviar métricas periódicas
        self._publicar_metricas_mqtt()
        
        return False
    
    def dibujar_interfaz_base(self, frame):
        """Interfaz visual base común"""
        if not self.mostrar_visual:
            return frame
        
        frame_display = frame.copy()
        
        # Línea virtual
        cv2.line(frame_display, (self.linea_x, 0), 
                (self.linea_x, frame_display.shape[0]), (0, 255, 255), 3)
        
        # Zona de conteo
        cv2.rectangle(frame_display,
                     (self.zona_conteo['x_start'], self.zona_conteo['y_start']),
                     (self.zona_conteo['x_end'], self.zona_conteo['y_end']),
                     (255, 0, 0), 2)
        
        # Panel base
        cv2.rectangle(frame_display, (10, 10), (400, 80), (0, 0, 0), -1)
        cv2.putText(frame_display, f"{self.get_tipo_objeto().upper()}: {self.contador_objetos}", 
                   (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
        
        # Estado del sistema
        self._dibujar_estado(frame_display)
        
        # Etiquetas
        cv2.putText(frame_display, "LINEA", (self.linea_x + 5, 25),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.putText(frame_display, "ZONA", (self.zona_conteo['x_start'], self.zona_conteo['y_start'] - 10),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
        
        return frame_display
    
    def _dibujar_estado(self, frame_display):
        """Dibujar estado del sistema"""
        tiempo_desde_ultimo = time.time() - self.tiempo_ultimo_conteo
        if tiempo_desde_ultimo < 1.0:
            cv2.putText(frame_display, "CONTANDO!", (20, 65),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        elif self.objeto_en_zona:
            tiempo_en_zona = time.time() - self.tiempo_objeto_entrada
            cv2.putText(frame_display, f"OBJETO LENTO: {tiempo_en_zona:.1f}s", (20, 65),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
        else:
            cv2.putText(frame_display, "ESPERANDO...", (20, 65),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 1)
    
    def _log_deteccion_rapida(self, area_cambio):
        """Log para detección rápida"""
        print(f"🚀 {self.get_tipo_objeto().upper()} RÁPIDO #{self.contador_objetos} DETECTADO!")
        print(f"   📊 Área de cambio: {area_cambio} píxeles")
        print(f"   ⚡ Tipo: MOVIMIENTO RÁPIDO")
    
    def _log_deteccion_lenta(self, tiempo_en_zona):
        """Log para detección lenta"""
        print(f"🐌 {self.get_tipo_objeto().upper()} LENTO #{self.contador_objetos} DETECTADO!")
        print(f"   📊 Tiempo en zona: {tiempo_en_zona:.2f}s")
        print(f"   ⏱️  Tipo: MOVIMIENTO LENTO")
    
    def resetear_sistema(self):
        """Resetear contador y estado"""
        self.contador_objetos = 0
        self.detecciones_rapidas = 0
        self.detecciones_lentas = 0
        self.tiempo_ultimo_conteo = 0
        self.frame_anterior = None
        self.objeto_en_zona = False
        self.tiempo_objeto_entrada = 0
        self.tiempo_inicio = time.time()
        
        # 📤 PUBLICAR RESET A MQTT/NODE-RED
        self._publicar_reset_mqtt()
        
        print("🔄 Sistema reseteado")
    
    def imprimir_resumen(self):
        """Imprimir resumen final"""
        tiempo_total = time.time() - self.tiempo_inicio
        if tiempo_total > 0:
            print(f"\n✅ RESUMEN {self.get_tipo_objeto().upper()}:")
            print(f"   {self.get_emoji()} TOTAL: {self.contador_objetos}")
            print(f"   ⚡ Velocidad: {self.contador_objetos/tiempo_total:.2f} obj/seg")
            print(f"   📊 FPS promedio: {self.frame_count/tiempo_total:.1f}")
            print(f"   🎯 Método: Detección directa por cambios")
    
    # Métodos abstractos que deben implementar las clases hijas
    @abstractmethod
    def get_tipo_objeto(self):
        """Retorna el tipo de objeto (ej: 'BOTELLA', 'CAJA')"""
        pass
    
    @abstractmethod
    def get_emoji(self):
        """Retorna el emoji del objeto"""
        pass
    
    @abstractmethod
    def ejecutar(self):
        """Método principal de ejecución"""
        pass
