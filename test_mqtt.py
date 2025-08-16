#!/usr/bin/env python3
# 🧪 Test MQTT sin cámara - Para probar Node-RED

import time
import random
from mqtt.mqtt_client import obtener_mqtt_publisher

def test_mqtt_sin_camara():
    """Probar envío MQTT sin necesidad de cámara"""
    print("🧪 TEST MQTT - Simulando detecciones para Node-RED")
    print("=" * 60)
    
    # Obtener publisher MQTT
    mqtt_pub = obtener_mqtt_publisher()
    
    if not mqtt_pub.conectar():
        print("❌ No se pudo conectar a MQTT")
        return
    
    print("✅ MQTT conectado - Enviando datos de prueba...")
    print("📺 Abre Node-RED dashboard: http://localhost:1880/ui")
    print("📡 Monitor MQTT: mosquitto_sub -h localhost -t 'mentor/+/+'")
    print()
    print("Presiona Ctrl+C para parar")
    print()
    
    contador_botellas = 0
    contador_cajas = 0
    
    try:
        while True:
            # Simular detección aleatoria
            if random.choice([True, False]):
                # Simular botella
                contador_botellas += 1
                area_cambio = random.randint(800, 1500)
                velocidad = random.uniform(1.5, 8.0)
                es_rapida = random.choice([True, False])
                
                mqtt_pub.publicar_deteccion(
                    tipo_objeto="botellas",
                    contador=contador_botellas,
                    velocidad=velocidad,
                    area_cambio=area_cambio,
                    es_rapida=es_rapida,
                    tiempo_en_zona=None if es_rapida else random.uniform(0.3, 1.2)
                )
                
                print(f"🍶 Botella #{contador_botellas} → MQTT (v: {velocidad:.2f}/s)")
                
            else:
                # Simular caja
                contador_cajas += 1
                area_cambio = random.randint(2000, 4000)
                velocidad = random.uniform(0.5, 3.0)
                tiempo_en_zona = random.uniform(0.4, 2.0)
                
                mqtt_pub.publicar_deteccion(
                    tipo_objeto="cajas",
                    contador=contador_cajas,
                    velocidad=velocidad,
                    area_cambio=area_cambio,
                    es_rapida=False,
                    tiempo_en_zona=tiempo_en_zona
                )
                
                print(f"📦 Caja #{contador_cajas} → MQTT (v: {velocidad:.2f}/s)")
            
            # Enviar métricas cada 10 detecciones
            if (contador_botellas + contador_cajas) % 5 == 0:
                fps = random.uniform(20, 30)
                total_frames = (contador_botellas + contador_cajas) * random.randint(50, 100)
                tiempo_total = time.time() % 3600  # Simular tiempo
                
                # Métricas para botellas
                if contador_botellas > 0:
                    mqtt_pub.publicar_metricas(
                        tipo_objeto="botellas",
                        fps=fps,
                        total_frames=total_frames,
                        tiempo_total=tiempo_total,
                        detecciones_rapidas=int(contador_botellas * 0.7),
                        detecciones_lentas=int(contador_botellas * 0.3)
                    )
                
                # Métricas para cajas
                if contador_cajas > 0:
                    mqtt_pub.publicar_metricas(
                        tipo_objeto="cajas",
                        fps=fps * 0.8,
                        total_frames=total_frames,
                        tiempo_total=tiempo_total,
                        detecciones_rapidas=int(contador_cajas * 0.2),
                        detecciones_lentas=int(contador_cajas * 0.8)
                    )
                
                print(f"📊 Métricas enviadas (FPS: {fps:.1f})")
            
            # Pausa aleatoria entre 1-5 segundos
            time.sleep(random.uniform(1, 5))
            
    except KeyboardInterrupt:
        print("\n🛑 Test interrumpido")
    
    finally:
        mqtt_pub.desconectar()
        print("📡 MQTT desconectado")
        print("\n🎯 Total enviado:")
        print(f"   🍶 Botellas: {contador_botellas}")
        print(f"   📦 Cajas: {contador_cajas}")

if __name__ == "__main__":
    test_mqtt_sin_camara()
