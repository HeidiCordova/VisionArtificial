# 🎛️ Configuración Completa Node-RED + MQTT + Mentor Monitor

## 📋 CHECKLIST DE INSTALACIÓN

### 1. ✅ Dependencias del Sistema
```bash
cd /home/orin/Desktop/L6visionc/mentor_monitor

# Opción A: Instalación automática
./install.sh

# Opción B: Manual
pip3 install -r requirements.txt
sudo apt install mosquitto mosquitto-clients
sudo systemctl start mosquitto
```

### 2. ✅ Verificar MQTT Broker
```bash
# Verificar que está ejecutándose
sudo systemctl status mosquitto

# Probar conexión
mosquitto_pub -h localhost -t "test" -m "hello"
mosquitto_sub -h localhost -t "test"
```

### 3. ✅ Instalar Node-RED
```bash
# Instalar Node.js
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt-get install -y nodejs

# Instalar Node-RED
sudo npm install -g --unsafe-perm node-red

# Instalar dashboard
cd ~/.node-red
npm install node-red-dashboard
npm install node-red-contrib-ui-gauge
cd -
```

### 4. ✅ Ejecutar Node-RED
```bash
# Iniciar Node-RED
node-red

# Abrir en navegador:
# Editor: http://localhost:1880
# Dashboard: http://localhost:1880/ui
```

## 🎛️ FLUJOS NODE-RED BÁSICOS

### Flujo 1: Recepción MQTT
```json
[
    {
        "id": "mqtt_broker",
        "type": "mqtt-broker",
        "name": "Local Mosquitto",
        "broker": "localhost",
        "port": "1883",
        "clientid": "nodered_mentor",
        "usetls": false,
        "protocolVersion": "4",
        "keepalive": "60",
        "cleansession": true
    },
    {
        "id": "mqtt_in_botellas",
        "type": "mqtt in",
        "name": "Botellas",
        "topic": "mentor/deteccion/botellas",
        "qos": "1",
        "broker": "mqtt_broker",
        "x": 150,
        "y": 100,
        "wires": [["process_botellas"]]
    },
    {
        "id": "process_botellas",
        "type": "function",
        "name": "Procesar Botellas",
        "func": "let data = JSON.parse(msg.payload);\nmsg.payload = {\n    contador: data.contador,\n    velocidad: Math.round(data.velocidad_deteccion * 100) / 100,\n    timestamp: new Date(data.timestamp).toLocaleTimeString(),\n    tipo: data.tipo_movimiento\n};\nreturn msg;",
        "x": 350,
        "y": 100,
        "wires": [["gauge_botellas", "chart_botellas", "debug_botellas"]]
    }
]
```

### Flujo 2: Dashboard Visualización
```json
[
    {
        "id": "gauge_botellas",
        "type": "ui_gauge",
        "name": "Contador Botellas",
        "group": "dashboard_group",
        "order": 1,
        "width": 6,
        "height": 4,
        "gtype": "gage",
        "title": "Botellas Detectadas",
        "label": "botellas",
        "format": "{{value}}",
        "min": 0,
        "max": "1000",
        "colors": ["#00b500","#e6e600","#ca3838"],
        "seg1": "300",
        "seg2": "600",
        "x": 550,
        "y": 80
    },
    {
        "id": "chart_botellas",
        "type": "ui_chart",
        "name": "Gráfica Botellas",
        "group": "dashboard_group",
        "order": 2,
        "width": 12,
        "height": 6,
        "label": "Detecciones en Tiempo Real",
        "chartType": "line",
        "legend": "true",
        "xformat": "HH:mm:ss",
        "interpolate": "linear",
        "nodata": "Esperando datos...",
        "dot": false,
        "ymin": "",
        "ymax": "",
        "removeOlder": "10",
        "removeOlderUnit": "60",
        "x": 550,
        "y": 140
    }
]
```

## 🧪 TESTING Y VALIDACIÓN

### Test 1: Envío MQTT sin cámara
```bash
# Ejecutar test simulado
python3 test_mqtt.py

# En otra terminal, monitorear
mosquitto_sub -h localhost -t "mentor/+/+"
```

### Test 2: Sistema completo
```bash
# Ejecutar detector real
python3 main.py --tipo botellas

# Presionar 'T' para test manual
# Ver datos en Node-RED dashboard
```

### Test 3: Verificar Node-RED
1. Abrir http://localhost:1880/ui
2. Ejecutar `python3 test_mqtt.py`
3. Ver datos actualizándose en tiempo real

## 📊 EJEMPLOS DE DASHBOARD NODE-RED

### Dashboard Layout Sugerido:
```
┌─────────────────────────────────────────────┐
│ 🍶 BOTELLAS                                 │
├─────────────────────────────────────────────┤
│ [Gauge: 42] [Velocidad: 2.3/s] [Estado: ON] │
│ [Gráfica histórica últimos 10 minutos]     │
└─────────────────────────────────────────────┘
┌─────────────────────────────────────────────┐
│ 📦 CAJAS                                    │
├─────────────────────────────────────────────┤
│ [Gauge: 18] [Velocidad: 1.1/s] [Estado: ON] │
│ [Gráfica histórica últimos 10 minutos]     │
└─────────────────────────────────────────────┘
┌─────────────────────────────────────────────┐
│ 📊 MÉTRICAS SISTEMA                         │
├─────────────────────────────────────────────┤
│ [FPS: 25.3] [Frames: 15234] [Tiempo: 10:23] │
└─────────────────────────────────────────────┘
```

### Nodos de Dashboard a agregar:
1. **ui_gauge** - Velocímetros para contadores
2. **ui_chart** - Gráficas de tiempo real
3. **ui_text** - Textos informativos
4. **ui_button** - Botones de control (opcional)
5. **ui_notification** - Alertas automáticas

## 🔧 CONFIGURACIÓN AVANZADA

### Configurar retención de datos:
```javascript
// En function node para histórico
if (!context.history) {
    context.history = [];
}

let data = JSON.parse(msg.payload);
context.history.push({
    timestamp: Date.now(),
    contador: data.contador,
    velocidad: data.velocidad_deteccion
});

// Mantener solo últimas 100 entradas
if (context.history.length > 100) {
    context.history.shift();
}

msg.payload = context.history;
return msg;
```

### Configurar alertas:
```javascript
// Alerta si velocidad > umbral
let data = JSON.parse(msg.payload);
if (data.velocidad_deteccion > 10) {
    msg.ui_control = {
        "method": "notify",
        "message": `¡Velocidad alta detectada: ${data.velocidad_deteccion.toFixed(2)} obj/s!`
    };
}
return msg;
```

## 🚨 TROUBLESHOOTING

### ❌ MQTT no conecta:
```bash
sudo systemctl restart mosquitto
sudo systemctl status mosquitto
```

### ❌ Node-RED no recibe datos:
1. Verificar tópico MQTT correcto
2. Verificar QoS = 1
3. Verificar formato JSON

### ❌ Dashboard vacío:
1. Verificar grupo de dashboard configurado
2. Verificar que nodos están conectados
3. Refrescar página del dashboard

## 🎯 COMANDOS DE OPERACIÓN

```bash
# Terminal 1: Broker MQTT
sudo systemctl start mosquitto

# Terminal 2: Node-RED
node-red

# Terminal 3: Monitor MQTT
mosquitto_sub -h localhost -t "mentor/+/+"

# Terminal 4: Sistema Mentor
cd /home/orin/Desktop/L6visionc/mentor_monitor
python3 main.py --tipo botellas

# Navegador: Dashboard
# http://localhost:1880/ui
```

---
🎛️ **Node-RED + MQTT + Mentor Monitor** - Monitoreo Industrial en Tiempo Real
