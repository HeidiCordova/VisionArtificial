# 🔧 Guía: Solución Node-RED + MQTT no Recibe Datos

## ❌ Problema Identificado

Tu flujo JSON tenía **errores en la lógica JavaScript** del nodo "Acumula conteo". El contador se estaba sumando incorrectamente en lugar de usar el valor real del MQTT.

## ✅ Solución Implementada

He creado un **flujo corregido** que:

1. **Usa el contador real** del mensaje MQTT (no suma +1 cada vez)
2. **Agrega nodos de debug** para diagnóstico  
3. **Mejora el formato** de los datos mostrados
4. **Incluye más visualizaciones** (velocidad, gráficas)

## 🚀 Pasos para Corregir

### 1. Verificar que MQTT Funciona ✅

```bash
# En terminal 1: Monitorear MQTT
mosquitto_sub -h localhost -t "mentor/+/+" -v

# En terminal 2: Generar datos de prueba
cd /home/orin/Desktop/L6visionc/mentor_monitor
python3 test_mqtt.py
```

### 2. Importar Flujo Corregido en Node-RED

1. **Abrir Node-RED**: http://localhost:1880
2. **Menú hamburguesa** (☰) → **Import** 
3. **Seleccionar archivo**: `node_red_flow_corregido.json`
4. **Deploy** (botón rojo arriba derecha)

### 3. Verificar Dashboard

1. **Abrir Dashboard**: http://localhost:1880/ui
2. **Ejecutar test**: `python3 test_mqtt.py`
3. **Ver datos en tiempo real** en el dashboard

## 📊 Diferencias del Flujo Corregido

### ❌ ANTES (Tu flujo original):
```javascript
// INCORRECTO: Sumaba +1 cada mensaje
global.set('total', (global.get('total')||0) + 1);
msg.payload.total = global.get('total');
```

### ✅ AHORA (Flujo corregido):
```javascript
// CORRECTO: Usa el contador real del MQTT
const contador = msg.payload.contador || 0;
let totalGlobal = global.get('total_detecciones') || 0;
totalGlobal = Math.max(totalGlobal, contador); // Usar el mayor
```

## 🎯 Nuevas Características

1. **🔍 Debug nodes** - Ver datos MQTT raw
2. **⚡ Gauge velocidad** - Velocidad de detección  
3. **📈 Gráfica tiempo real** - Timeline de detecciones
4. **🎨 Estado con colores** - Verde/Amarillo/Rojo
5. **📋 Tabla metricas mejorada** - Más columnas

## 🧪 Proceso de Testing

```bash
# 1. Abrir 3 terminales:

# Terminal 1: Monitorear MQTT
mosquitto_sub -h localhost -t "mentor/+/+" -v

# Terminal 2: Ejecutar test
python3 test_mqtt.py

# Terminal 3: Ver dashboard
firefox http://localhost:1880/ui
```

## 🔧 Si Aún No Funciona

### Verificar Mosquitto:
```bash
sudo systemctl status mosquitto
sudo systemctl restart mosquitto
```

### Verificar Node-RED:
```bash
# Reiniciar Node-RED
killall node-red
node-red &
```

### Verificar Conexión MQTT en Node-RED:
1. **Doble click** en nodo MQTT
2. **Verificar broker**: `localhost:1883` 
3. **Client ID**: `nodered_mentor`
4. **QoS**: `1`

## 📤 Archivos Creados

- ✅ `node_red_flow_corregido.json` - Flujo funcional
- ✅ `test_mqtt.py` - Script de prueba 
- ✅ Todo el sistema MQTT funcionando

## 🎉 Resultado Esperado

Después de importar el flujo corregido, deberías ver:

1. **Gauge contador** incrementando con cada detección
2. **Gauge velocidad** mostrando obj/s  
3. **Gráfica en tiempo real** con línea temporal
4. **Tabla de métricas** actualizándose cada 5s
5. **Estado del sistema** con colores

---

**💡 TIP**: Usa los nodos **Debug** para ver exactamente qué datos está recibiendo Node-RED del MQTT. Esto te ayudará a diagnosticar cualquier problema futuro.
