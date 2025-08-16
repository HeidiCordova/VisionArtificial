#!/usr/bin/env python3
"""
mqtt_client.py - Cliente MQTT para envío de datos en tiempo real a Node-RED
Maneja la conexión MQTT y publicación de conteos de detección
"""
import json
import time
from datetime import datetime
import threading
import queue

try:
    import paho.mqtt.client as mqtt
    print("✅ paho-mqtt disponible")
except ImportError:
    print("❌ Error: Instala paho-mqtt con: pip install paho-mqtt")
    mqtt = None

class MQTTPublisher:
    def __init__(self, broker_host="localhost", broker_port=1883, 
                 client_id="mentor_monitor"):
        """
        Inicializar cliente MQTT para Node-RED
        
        Args:
            broker_host: IP del broker MQTT (localhost para local)
            broker_port: Puerto del broker (1883 por defecto)
            client_id: ID único del cliente
        """
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.client_id = client_id
        self.client = None
        self.connected = False
        
        # Cola de mensajes para envío asíncrono
        self.message_queue = queue.Queue()
        self.publisher_thread = None
        self.running = False
        
        # Configuración de tópicos
        self.topics = {
            'botellas': 'mentor/deteccion/botellas',
            'cajas': 'mentor/deteccion/cajas',
            'sistema': 'mentor/sistema/estado',
            'metricas': 'mentor/metricas/tiempo_real'
        }
        
        if mqtt is None:
            print("⚠️  MQTT no disponible. Instala con: pip install paho-mqtt")
            return
            
        self._configurar_cliente()
    
    def _configurar_cliente(self):
        """Configurar cliente MQTT compatible con todas las versiones"""
        if mqtt is None:
            return
        
        try:
            # Para paho-mqtt 2.0+
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id=self.client_id)
            print("✅ Usando paho-mqtt 2.0+ API")
        except (AttributeError, TypeError):
            # Para paho-mqtt 1.x
            self.client = mqtt.Client(client_id=self.client_id)
            print("✅ Usando paho-mqtt 1.x API")
        
        # Callbacks
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_publish = self._on_publish
        
        # Configurar last will (mensaje si se desconecta)
        will_payload = json.dumps({
            "timestamp": datetime.now().isoformat(),
            "client_id": self.client_id,
            "status": "desconectado",
            "mensaje": "Sistema de detección desconectado inesperadamente"
        })
        self.client.will_set(self.topics['sistema'], will_payload, qos=1, retain=True)
    
    def _on_connect(self, client, userdata, flags, rc):
        """Callback cuando se conecta al broker"""
        if rc == 0:
            self.connected = True
            print(f"✅ MQTT conectado a {self.broker_host}:{self.broker_port}")
            
            # Enviar mensaje de conexión
            self._publish_system_status("conectado", "Sistema de detección iniciado")
        else:
            self.connected = False
            print(f"❌ Error conectando MQTT. Código: {rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        """Callback cuando se desconecta del broker"""
        self.connected = False
        if rc != 0:
            print(f"⚠️  MQTT desconectado inesperadamente. Código: {rc}")
        else:
            print(f"📡 MQTT desconectado correctamente. Código: {rc}")
    
    def _on_publish(self, client, userdata, mid):
        """Callback cuando se publica un mensaje"""
        # Para debug más detallado si es necesario
        print(f"📤 Mensaje {mid} publicado exitosamente")
    
    def conectar(self):
        """Conectar al broker MQTT con reintentos"""
        if mqtt is None:
            print("⚠️  MQTT no disponible")
            return False
        
        max_intentos = 3
        for intento in range(max_intentos):
            try:
                print(f"📡 Intento {intento + 1}/{max_intentos} - Conectando a {self.broker_host}:{self.broker_port}")
                self.client.connect(self.broker_host, self.broker_port, 60)
                
                # Iniciar loop en thread separado
                self.client.loop_start()
                
                # Esperar conexión con timeout
                tiempo_espera = 0
                while not self.connected and tiempo_espera < 10:
                    time.sleep(0.5)
                    tiempo_espera += 0.5
                
                if self.connected:
                    # Iniciar thread de publicación
                    self.running = True
                    self.publisher_thread = threading.Thread(target=self._publisher_worker)
                    self.publisher_thread.daemon = True
                    self.publisher_thread.start()
                    
                    print("🚀 Sistema MQTT iniciado correctamente")
                    return True
                else:
                    print(f"❌ Timeout conectando (intento {intento + 1})")
                    
            except Exception as e:
                print(f"❌ Error en intento {intento + 1}: {e}")
                
            if intento < max_intentos - 1:
                print("⏳ Esperando 2 segundos antes del siguiente intento...")
                time.sleep(2)
        
        print("❌ No se pudo conectar después de varios intentos")
        return False
    
    def desconectar(self):
        """Desconectar del broker MQTT limpiamente"""
        if mqtt is None:
            return
            
        try:
            self.running = False
            
            # Enviar mensaje de desconexión
            if self.connected:
                self._publish_system_status("desconectando", "Sistema cerrándose normalmente")
                time.sleep(0.5)  # Dar tiempo para enviar el mensaje
            
            if self.client:
                self.client.loop_stop()
                self.client.disconnect()
                
            if self.publisher_thread:
                self.publisher_thread.join(timeout=2)
                
            print("📡 MQTT desconectado correctamente")
            
        except Exception as e:
            print(f"❌ Error desconectando MQTT: {e}")
    
    def _publisher_worker(self):
        """Worker thread para publicar mensajes de forma asíncrona"""
        while self.running:
            try:
                # Obtener mensaje de la cola (timeout 1 segundo)
                mensaje = self.message_queue.get(timeout=1)
                
                if self.connected and self.client:
                    result = self.client.publish(
                        mensaje['topic'], 
                        mensaje['payload'], 
                        qos=mensaje.get('qos', 0),
                        retain=mensaje.get('retain', False)
                    )
                    
                    if result.rc == mqtt.MQTT_ERR_SUCCESS:
                        print(f"✅ Mensaje enviado a '{mensaje['topic']}'")
                    else:
                        print(f"❌ Error publicando MQTT: {result.rc}")
                else:
                    print("⚠️  No conectado, mensaje descartado")
                
                self.message_queue.task_done()
                
            except queue.Empty:
                continue
            except Exception as e:
                print(f"❌ Error en publisher worker: {e}")
    
    def _enviar_mensaje(self, topic, payload, qos=0, retain=False):
        """Enviar mensaje a la cola de publicación"""
        if mqtt is None:
            return
            
        mensaje = {
            'topic': topic,
            'payload': json.dumps(payload, ensure_ascii=False),
            'qos': qos,
            'retain': retain
        }
        
        try:
            self.message_queue.put(mensaje, timeout=1)
        except queue.Full:
            print("⚠️  Cola MQTT llena, mensaje descartado")
    
    def publicar_deteccion(self, tipo_objeto, contador):
        """
        Publicar detección simplificada para Node-RED
        
        Args:
            tipo_objeto: 'botellas' o 'cajas'
            contador: Número actual de objetos detectados
        """
        if not self.connected:
            print("⚠️  MQTT no conectado, no se puede enviar detección")
            return False
        
        timestamp = datetime.now()
        
        # Payload simplificado - solo lo esencial
        payload = {
            "timestamp": timestamp.isoformat(),
            "tipo_objeto": tipo_objeto,
            "contador": contador
        }
        
        # Publicar en tópico específico del objeto
        topic = self.topics.get(tipo_objeto, f"mentor/deteccion/{tipo_objeto}")
        self._enviar_mensaje(topic, payload, qos=1)
        
        print(f"📤 MQTT → {tipo_objeto.upper()} #{contador} enviado a Node-RED")
        return True
    
    def publicar_metricas(self, tipo_objeto, fps, total_frames, tiempo_total, 
                         detecciones_rapidas, detecciones_lentas):
        """Publicar métricas en tiempo real"""
        if not self.connected:
            print("⚠️  MQTT no conectado, no se pueden enviar métricas")
            return False
        
        timestamp = datetime.now()
        
        payload = {
            "timestamp": timestamp.isoformat(),
            "tipo_objeto": tipo_objeto,
            "fps_actual": round(fps, 1),
            "total_frames": total_frames,
            "tiempo_total_segundos": round(tiempo_total, 1),
            "detecciones_rapidas": detecciones_rapidas,
            "detecciones_lentas": detecciones_lentas,
            "total_detecciones": detecciones_rapidas + detecciones_lentas,
            "velocidad_promedio": round((detecciones_rapidas + detecciones_lentas) / tiempo_total * 60, 2) if tiempo_total > 0 else 0,
            "client_id": self.client_id,
            "evento": "metricas_tiempo_real"
        }
        
        self._enviar_mensaje(self.topics['metricas'], payload)
        print(f"📊 Métricas enviadas: {payload['total_detecciones']} detecciones, {payload['fps_actual']} FPS")
        return True
    
    def _publish_system_status(self, status, mensaje=""):
        """Publicar estado del sistema"""
        payload = {
            "timestamp": datetime.now().isoformat(),
            "client_id": self.client_id,
            "status": status,
            "mensaje": mensaje,
            "evento": "estado_sistema",
            "sistema": "detector_mentor"
        }
        
        self._enviar_mensaje(self.topics['sistema'], payload, qos=1, retain=True)
        print(f"🔧 Estado del sistema: {status} - {mensaje}")
    
    def publicar_reset_contador(self, tipo_objeto):
        """Publicar evento de reset de contador"""
        if not self.connected:
            print("⚠️  MQTT no conectado, no se puede resetear contador")
            return False
        
        payload = {
            "timestamp": datetime.now().isoformat(),
            "tipo_objeto": tipo_objeto,
            "contador": 0
        }
        
        topic = self.topics.get(tipo_objeto, f"mentor/deteccion/{tipo_objeto}")
        self._enviar_mensaje(topic, payload, qos=1)
        
        print(f"📤 MQTT → Reset {tipo_objeto.upper()} enviado a Node-RED")
        return True
    
    def enviar_alerta(self, tipo_alerta, mensaje, nivel="info"):
        """Enviar alerta al sistema de monitoreo"""
        if not self.connected:
            print("⚠️  MQTT no conectado, no se puede enviar alerta")
            return False
        
        payload = {
            "timestamp": datetime.now().isoformat(),
            "tipo_alerta": tipo_alerta,
            "mensaje": mensaje,
            "nivel": nivel,  # info, warning, error, critical
            "client_id": self.client_id,
            "evento": "alerta_sistema"
        }
        
        self._enviar_mensaje("mentor/alertas", payload, qos=2)
        print(f"🚨 Alerta enviada: {tipo_alerta} - {mensaje}")
        return True
    
    def is_connected(self):
        """Verificar si está conectado"""
        return self.connected and mqtt is not None

# Instancia global
mqtt_publisher = None

def obtener_mqtt_publisher(broker_host="localhost", broker_port=1883):
    """Obtener instancia global del publisher MQTT"""
    global mqtt_publisher
    
    if mqtt_publisher is None:
        mqtt_publisher = MQTTPublisher(broker_host, broker_port)
        
    return mqtt_publisher

# Función de prueba para validar funcionamiento
def probar_mqtt():
    """Función de prueba rápida"""
    print("🧪 Probando cliente MQTT...")
    
    publisher = obtener_mqtt_publisher()
    
    if publisher.conectar():
        print("✅ Conexión exitosa!")
        
        # Enviar datos de prueba simplificados
        publisher.publicar_deteccion("botellas", 1)
        publisher.publicar_deteccion("cajas", 1)
        publisher.publicar_metricas("general", 30.0, 1000, 33.3, 5, 3)
        publisher.enviar_alerta("test", "Prueba de alerta", "info")
        
        time.sleep(2)
        publisher.desconectar()
        print("✅ Prueba completada")
    else:
        print("❌ Conexión fallida")

if __name__ == "__main__":
    probar_mqtt()