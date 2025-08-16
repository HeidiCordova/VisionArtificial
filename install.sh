#!/bin/bash
# 🚀 Script de instalación automática - Mentor Monitor + MQTT + Node-RED

echo "🎯 MENTOR MONITOR - INSTALACIÓN COMPLETA"
echo "=========================================="

# Colores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Función para logging
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Verificar que estamos en el directorio correcto
if [ ! -f "main.py" ]; then
    log_error "Ejecuta este script desde el directorio mentor_monitor/"
    exit 1
fi

log_info "🔍 Verificando sistema..."

# 1. INSTALAR DEPENDENCIAS PYTHON
log_info "📦 Instalando dependencias Python..."
if command -v pip3 &> /dev/null; then
    pip3 install -r requirements.txt
elif command -v pip &> /dev/null; then
    pip install -r requirements.txt
else
    log_error "pip no encontrado. Instala Python y pip primero."
    exit 1
fi

# 2. INSTALAR MOSQUITTO MQTT BROKER
log_info "📡 Instalando Mosquitto MQTT Broker..."
if command -v apt &> /dev/null; then
    sudo apt update
    sudo apt install -y mosquitto mosquitto-clients
    
    # Configurar Mosquitto
    sudo systemctl enable mosquitto
    sudo systemctl start mosquitto
    
    log_info "✅ Mosquitto instalado y ejecutándose"
elif command -v yum &> /dev/null; then
    sudo yum install -y mosquitto mosquitto-clients
    sudo systemctl enable mosquitto
    sudo systemctl start mosquitto
else
    log_warn "⚠️  Instala Mosquitto manualmente para tu distribución"
fi

# 3. INSTALAR NODE-RED (OPCIONAL)
read -p "¿Instalar Node-RED? (y/n): " install_nodered
if [[ $install_nodered =~ ^[Yy]$ ]]; then
    log_info "🎛️  Instalando Node-RED..."
    
    # Verificar Node.js
    if ! command -v node &> /dev/null; then
        log_info "📦 Instalando Node.js..."
        curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
        sudo apt-get install -y nodejs
    fi
    
    # Instalar Node-RED globalmente
    sudo npm install -g --unsafe-perm node-red
    
    # Instalar dashboard para Node-RED
    cd ~/.node-red
    npm install node-red-dashboard
    cd -
    
    log_info "✅ Node-RED instalado. Ejecuta 'node-red' para iniciarlo"
fi

# 4. VERIFICAR INSTALACIÓN
log_info "🧪 Verificando instalación..."

# Verificar Python packages
python3 -c "import cv2, paho.mqtt.client; print('✅ OpenCV y MQTT OK')" 2>/dev/null || log_error "❌ Error en dependencias Python"

# Verificar Mosquitto
if systemctl is-active --quiet mosquitto; then
    log_info "✅ Mosquitto ejecutándose"
else
    log_warn "⚠️  Mosquitto no está ejecutándose"
fi

# Verificar conexión MQTT
if command -v mosquitto_pub &> /dev/null; then
    mosquitto_pub -h localhost -t "test/mentor" -m "test" 2>/dev/null && log_info "✅ MQTT broker funcionando" || log_warn "⚠️  MQTT broker no responde"
fi

# 5. PROBAR SISTEMA
log_info "🚀 Probando sistema..."
python3 main.py --version || log_error "❌ Error ejecutando main.py"

# 6. INFORMACIÓN FINAL
echo ""
echo "🎉 INSTALACIÓN COMPLETADA"
echo "=========================="
echo ""
echo "📋 COMANDOS ÚTILES:"
echo "  • Ejecutar detector:     python3 main.py"
echo "  • Solo botellas:         python3 main.py --tipo botellas"
echo "  • Solo cajas:            python3 main.py --tipo cajas"
echo "  • Probar MQTT:           mosquitto_sub -h localhost -t 'mentor/+/+'"
echo ""

if [[ $install_nodered =~ ^[Yy]$ ]]; then
    echo "🎛️  NODE-RED:"
    echo "  • Iniciar Node-RED:      node-red"
    echo "  • Dashboard:             http://localhost:1880/ui"
    echo "  • Editor:                http://localhost:1880"
    echo ""
fi

echo "📤 TÓPICOS MQTT:"
echo "  • Botellas:              mentor/deteccion/botellas"
echo "  • Cajas:                 mentor/deteccion/cajas"
echo "  • Estado sistema:        mentor/sistema/estado"
echo "  • Métricas:              mentor/metricas/tiempo_real"
echo ""

echo "📚 DOCUMENTACIÓN:"
echo "  • README.md              Información general"
echo "  • docs/node_red_setup.md Configuración Node-RED"
echo "  • config/mqtt_config.json Configuración MQTT"
echo ""

log_info "🎯 ¡Sistema listo para detectar botellas y cajas!"
echo "   Datos enviados en tiempo real a Node-RED vía MQTT"
