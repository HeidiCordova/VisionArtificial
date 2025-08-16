# 🎛️ Flujos Node-RED para Mentor Monitor

## 1. FLUJO BÁSICO DE RECEPCIÓN

```json
[
    {
        "id": "mqtt_botellas",
        "type": "mqtt in",
        "name": "Botellas MQTT",
        "topic": "mentor/deteccion/botellas",
        "qos": "1",
        "broker": "localhost_broker",
        "x": 150,
        "y": 100
    },
    {
        "id": "debug_botellas",
        "type": "debug",
        "name": "Debug Botellas",
        "x": 400,
        "y": 100
    }
]
```

## 2. DASHBOARD EN TIEMPO REAL

### Dashboard Gauge (Velocímetro)
- **Nodo**: ui_gauge
- **Topic**: mentor/deteccion/botellas
- **Valor**: msg.payload.contador
- **Rango**: 0 - 1000

### Dashboard Chart (Gráfica en tiempo real)
- **Nodo**: ui_chart
- **Topic**: mentor/deteccion/+
- **Valor**: msg.payload.contador
- **Tiempo**: últimos 10 minutos

### Dashboard Text (Contador actual)
- **Nodo**: ui_text
- **Topic**: mentor/deteccion/botellas
- **Valor**: "Botellas: " + msg.payload.contador

## 3. FUNCIÓN DE PROCESAMIENTO

```javascript
// Function node para procesar datos
let payload = msg.payload;

// Extraer datos del mensaje MQTT
let contador = payload.contador;
let velocidad = payload.velocidad_deteccion;
let tipo = payload.tipo_objeto;
let timestamp = new Date(payload.timestamp);

// Crear mensaje para dashboard
msg.payload = {
    "contador": contador,
    "velocidad": Math.round(velocidad * 100) / 100,
    "tipo": tipo.toUpperCase(),
    "hora": timestamp.toLocaleTimeString(),
    "timestamp": timestamp.getTime()
};

return msg;
```

## 4. ALERTAS Y NOTIFICACIONES

### Alerta por velocidad alta
```javascript
// Si la velocidad > 10 objetos/seg, enviar alerta
if (msg.payload.velocidad_deteccion > 10) {
    msg.payload = {
        "alert": "VELOCIDAD ALTA",
        "velocidad": msg.payload.velocidad_deteccion,
        "tipo": msg.payload.tipo_objeto
    };
    return msg;
}
```

### Dashboard notification
- **Nodo**: ui_notification
- **Mensaje**: "¡Línea de producción muy activa!"

## 5. HISTÓRICO Y BASE DE DATOS

### Almacenar en SQLite
```javascript
// Preparar datos para base de datos
msg.topic = "INSERT INTO detecciones (timestamp, tipo, contador, velocidad) VALUES (?, ?, ?, ?)";
msg.payload = [
    msg.payload.timestamp,
    msg.payload.tipo_objeto,
    msg.payload.contador,
    msg.payload.velocidad_deteccion
];
return msg;
```

## 6. CONFIGURACIÓN MQTT BROKER

### Configurar conexión local:
- **Server**: localhost
- **Port**: 1883
- **Client ID**: nodered_mentor
- **Topics**:
  - `mentor/deteccion/botellas`
  - `mentor/deteccion/cajas`
  - `mentor/sistema/estado`
  - `mentor/metricas/tiempo_real`

## 7. EJEMPLOS DE TÓPICOS MQTT

### Suscribirse a todo:
```
mentor/+/+
```

### Solo detecciones:
```
mentor/deteccion/+
```

### Solo botellas:
```
mentor/deteccion/botellas
```

## 8. ESTRUCTURA DE DATOS MQTT

### Mensaje de detección:
```json
{
  "timestamp": "2025-07-13T13:30:15.123456",
  "timestamp_unix": 1721742615,
  "tipo_objeto": "botellas",
  "contador": 42,
  "velocidad_deteccion": 2.35,
  "area_cambio": 1250,
  "tipo_movimiento": "rapido",
  "tiempo_en_zona": null,
  "client_id": "mentor_monitor",
  "evento": "nueva_deteccion"
}
```

### Mensaje de métricas:
```json
{
  "timestamp": "2025-07-13T13:30:15.123456",
  "tipo_objeto": "botellas",
  "fps_actual": 25.3,
  "total_frames": 15234,
  "tiempo_total_segundos": 602.1,
  "detecciones_rapidas": 38,
  "detecciones_lentas": 4,
  "total_detecciones": 42,
  "client_id": "mentor_monitor",
  "evento": "metricas_tiempo_real"
}
```

## 9. COMANDOS DE INSTALACIÓN

```bash
# Instalar MQTT broker (Mosquitto)
sudo apt update
sudo apt install mosquitto mosquitto-clients

# Iniciar broker
sudo systemctl start mosquitto
sudo systemctl enable mosquitto

# Probar conexión
mosquitto_sub -h localhost -t "mentor/+/+"
```

## 10. URL DEL DASHBOARD

Una vez configurado Node-RED:
- **Dashboard**: http://localhost:1880/ui
- **Editor**: http://localhost:1880

---
🎛️ **Node-RED + Mentor Monitor** - Monitoreo en tiempo real
