# 📝 Sistema de logs
#!/usr/bin/env python3
"""
logger.py - Sistema de logging centralizado
"""
import logging
import os
from datetime import datetime

class MentorLogger:
    def __init__(self, nombre_modulo="mentor_monitor", nivel=logging.INFO):
        self.logger = logging.getLogger(nombre_modulo)
        self.logger.setLevel(nivel)
        
        # Evitar duplicar handlers
        if not self.logger.handlers:
            self._configurar_handlers()
    
    def _configurar_handlers(self):
        """Configurar handlers para consola y archivo"""
        # Formato de logs
        formato = logging.Formatter(
            '%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # Handler para consola
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formato)
        self.logger.addHandler(console_handler)
        
        # Handler para archivo (opcional)
        try:
            log_dir = "logs"
            if not os.path.exists(log_dir):
                os.makedirs(log_dir)
            
            log_file = os.path.join(log_dir, f"mentor_{datetime.now().strftime('%Y%m%d')}.log")
            file_handler = logging.FileHandler(log_file)
            file_handler.setFormatter(formato)
            self.logger.addHandler(file_handler)
        except Exception as e:
            self.logger.warning(f"No se pudo crear archivo de log: {e}")
    
    def info(self, mensaje):
        self.logger.info(mensaje)
    
    def warning(self, mensaje):
        self.logger.warning(mensaje)
    
    def error(self, mensaje):
        self.logger.error(mensaje)
    
    def debug(self, mensaje):
        self.logger.debug(mensaje)
    
    def deteccion(self, tipo_objeto, contador, velocidad=None):
        """Log específico para detecciones"""
        if velocidad:
            self.info(f"🎯 {tipo_objeto} #{contador} detectado | Velocidad: {velocidad:.2f}/seg")
        else:
            self.info(f"🎯 {tipo_objeto} #{contador} detectado")

# Instancia global del logger
mentor_logger = MentorLogger()
