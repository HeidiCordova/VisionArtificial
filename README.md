# 🎯 Mentor Monitor - Sistema de Detección Inteligente + MQTT + Node-RED

Sistema modular para detección de objetos (botellas y cajas) usando visión por computadora y stream RTSP, con **integración MQTT en tiempo real para Node-RED**.

## 🚀 NUEVA CARACTERÍSTICA: INTEGRACIÓN MQTT

✅ **Datos en tiempo real a Node-RED**  
✅ **Sin base de datos intermedia**  
✅ **Publicación automática cada detección**  
✅ **Métricas periódicas**  
✅ **Dashboards instantáneos**  

## 🏗️ Arquitectura Modular

```
mentor_monitor/
├── main.py                     # 🎯 Orquestador principal
├── mqtt/                       # 📤 NUEVO: Integración MQTT
│   └── mqtt_client.py         # Cliente MQTT para Node-RED
├── config/                     # ⚙️ Configuraciones
│   ├── settings.json          # Configuraciones generales
│   ├── mqtt_config.json       # 📤 NUEVO: Config MQTT
│   ├── botellas_config.json   # Parámetros específicos botellas
│   └── cajas_config.json      # Parámetros específicos cajas
├── core/                       # 🏛️ Núcleo del sistema
│   ├── base_detector.py       # Clase base común + MQTT
│   ├── bottle_detector.py     # Detector botellas
│   ├── box_detector.py        # Detector cajas (40x20x28cm)
│   └── rtsp_manager.py        # Manejo de stream RTSP
├── docs/                       # 📚 NUEVO: Documentación
│   └── node_red_setup.md      # Guía completa Node-RED
├── utils/                      # 🛠️ Utilidades
│   ├── logger.py              # Sistema de logs
│   ├── validator.py           # Validaciones comunes
│   └── metrics.py             # Métricas y estadísticas
├── storage/                    # 💾 Almacenamiento
│   ├── sqlite_handler.py      # Base de datos
│   └── mqtt_publisher.py      # Comunicación
├── tests/                      # 🧪 Pruebas
│   ├── test_bottles.py        # Pruebas botellas
│   └── test_boxes.py          # Pruebas cajas
├── requirements.txt            # 📦 NUEVO: Dependencias
└── install.sh                  # 🚀 NUEVO: Instalación automática
```

## � FLUJO MQTT → NODE-RED

```
Detección Python → MQTT Broker → Node-RED → Dashboard en Tiempo Real
```

### 📤 Datos Enviados Automáticamente:

1. **Cada detección** → `mentor/deteccion/botellas` o `mentor/deteccion/cajas`
2. **Métricas cada 5s** → `mentor/metricas/tiempo_real`
3. **Estado sistema** → `mentor/sistema/estado`
4. **Reset contador** → Topic específico del objeto

## 🚀 Instalación Rápida

```bash
# 1. Instalación automática completa
./install.sh

# 2. O manual:
pip3 install -r requirements.txt

# 3. Instalar MQTT broker
sudo apt install mosquitto mosquitto-clients
sudo systemctl start mosquitto
```

## 🎮 Uso del Sistema

### Modo Interactivo (Recomendado)
```bash
python main.py
```

### Modo Directo con MQTT
```bash
# Detectar botellas con MQTT automático
python main.py --tipo botellas

# Detectar cajas con MQTT automático  
python main.py --tipo cajas
```

### Monitorear MQTT en Terminal
```bash
# Ver todos los mensajes MQTT
mosquitto_sub -h localhost -t "mentor/+/+"

# Solo detecciones
mosquitto_sub -h localhost -t "mentor/deteccion/+"

# Solo botellas
mosquitto_sub -h localhost -t "mentor/deteccion/botellas"
```

## 📊 Estructura de Datos MQTT

### Mensaje de Detección (Enviado automáticamente):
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

### Mensaje de Métricas (Cada 5 segundos):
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

## 🎛️ Node-RED Dashboard

### Instalación Node-RED:
```bash
# Instalar Node.js y Node-RED
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt-get install -y nodejs
sudo npm install -g --unsafe-perm node-red

# Instalar dashboard
cd ~/.node-red
npm install node-red-dashboard
```

### Ejecutar Node-RED:
```bash
node-red
```

### URLs:
- **Dashboard**: http://localhost:1880/ui
- **Editor**: http://localhost:1880

### Nodos MQTT a configurar:
1. **mqtt in** → Topic: `mentor/deteccion/+`
2. **ui_gauge** → Velocímetro de velocidad
3. **ui_chart** → Gráfica de contadores
4. **ui_text** → Contador actual
5. **debug** → Ver datos raw

## 🎯 Tópicos MQTT

| Tópico | Descripción | Datos |
|--------|-------------|-------|
| `mentor/deteccion/botellas` | Detecciones de botellas | Contador, velocidad, timestamp |
| `mentor/deteccion/cajas` | Detecciones de cajas | Contador, velocidad, timestamp |
| `mentor/sistema/estado` | Estado del sistema | Conexión, errores, status |
| `mentor/metricas/tiempo_real` | Métricas cada 5s | FPS, frames, estadísticas |

## 🎮 Controles Durante Ejecución

- **V**: Toggle visual on/off
- **R**: Reset contador (+ envío MQTT)
- **T**: Test manual (+ envío MQTT)
- **Q/ESC**: Salir (+ desconexión MQTT)

## 🍶 Detector de Botellas + MQTT

- **Optimizado para**: Objetos pequeños y rápidos
- **Zona de detección**: 70 píxeles de ancho
- **MQTT**: Publicación instantánea cada detección
- **Topic**: `mentor/deteccion/botellas`

## 📦 Detector de Cajas + MQTT

- **Optimizado para**: Cajas 40cm x 20cm x 28cm
- **Zona de detección**: 160 píxeles de ancho  
- **MQTT**: Publicación con datos de tamaño
- **Topic**: `mentor/deteccion/cajas`

## ⚙️ Configuración MQTT

Edita `config/mqtt_config.json`:
```json
{
  "broker": {
    "host": "localhost",
    "port": 1883
  },
  "topics": {
    "botellas": "mentor/deteccion/botellas",
    "cajas": "mentor/deteccion/cajas"
  }
}
```

## 🧪 Testing MQTT

```bash
# 1. Ejecutar detector
python main.py --tipo botellas

# 2. En otra terminal, escuchar MQTT
mosquitto_sub -h localhost -t "mentor/+/+"

# 3. Presionar 'T' en el detector para test manual
# 4. Ver mensaje JSON en tiempo real
```

## � Documentación Completa

- **README.md** → Esta guía
- **docs/node_red_setup.md** → Configuración completa Node-RED
- **config/mqtt_config.json** → Configuración MQTT
- **install.sh** → Script de instalación automática

## � Troubleshooting MQTT

### MQTT no conecta:
```bash
# Verificar broker
sudo systemctl status mosquitto

# Reiniciar broker
sudo systemctl restart mosquitto

# Probar conexión
mosquitto_pub -h localhost -t "test" -m "hello"
```

### Node-RED no recibe datos:
1. Verificar tópico MQTT en Node-RED
2. Comprobar QoS (usar QoS 1)
3. Verificar que el detector está ejecutándose

## 🎉 Características Completas

✅ **Arquitectura modular** - Fácil extensión  
✅ **Detección adaptativa** - Objetos rápidos y lentos  
✅ **MQTT en tiempo real** - Node-RED automático  
✅ **Dashboards instantáneos** - Sin configuración compleja  
✅ **Configuración flexible** - JSON editable  
✅ **Instancia única** - Evita conflictos  
✅ **Logs centralizados** - Debugging fácil  
✅ **Métricas automáticas** - Enviadas cada 5s  
✅ **Compatible botellas/cajas** - Algoritmos específicos  
✅ **Instalación automática** - Un comando  

---
🎯 **Mentor Monitor v1.0.0** - Sistema de Detección Inteligente + MQTT + Node-RED  
📤 **Datos en tiempo real** - Python → MQTT → Node-RED → Dashboard
