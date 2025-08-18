#!/usr/bin/env python3
"""
main.py - Orquestador principal ACTUALIZADO del sistema Mentor Monitor
Soporta detección clásica (CV) y universal (IA) con hot-swapping
"""
import sys
import argparse
import os
from pathlib import Path

# Detectores clásicos (existentes)
from core.bottle_detector import BottleDetector
from core.box_detector import BoxDetector

# Detector universal (nuevo)
from core.universal_detector import UniversalDetector

class MentorMonitor:
    def __init__(self):
        # Detectores clásicos (CV tradicional)
        self.detectores_clasicos = {
            'botellas': BottleDetector,
            'cajas': BoxDetector,
            'bottles': BottleDetector,  # Alias en inglés
            'boxes': BoxDetector        # Alias en inglés
        }
        
        # Detector universal (IA)
        self.detector_universal = UniversalDetector
        
        # Modelos disponibles
        self.modelos_disponibles = self._buscar_modelos()
    
    def _buscar_modelos(self):
        """Buscar modelos disponibles en el directorio models/"""
        modelos = {}
        models_dir = Path("models")
        
        if not models_dir.exists():
            return modelos
        
        # Extensiones soportadas
        extensiones_soportadas = ['.pt', '.onnx', '.h5', '.pb', '.pth', '.pkl']
        
        for subdir in models_dir.iterdir():
            if subdir.is_dir():
                tipo = subdir.name
                modelos[tipo] = []
                
                for archivo in subdir.rglob("*"):
                    if archivo.suffix in extensiones_soportadas:
                        modelos[tipo].append(str(archivo))
        
        return modelos
    
    def mostrar_menu(self):
        """Mostrar menú interactivo mejorado"""
        print("\n" + "="*70)
        print("🎯 MENTOR MONITOR - SISTEMA DE DETECCIÓN UNIVERSAL")
        print("="*70)
        print("Selecciona el modo de detección:")
        print()
        
        # Detectores clásicos
        print("📊 DETECCIÓN CLÁSICA (Computer Vision):")
        print("1. 🍶 BOTELLAS - Detección rápida por cambios")
        print("2. 📦 CAJAS - Detección de cajas 40x20x28cm")
        print()
        
        # Detector universal
        print("🤖 DETECCIÓN UNIVERSAL (Inteligencia Artificial):")
        print("3. 🧠 IA UNIVERSAL - Cualquier modelo (YOLO, TensorFlow, ONNX, PyTorch)")
        
        # Mostrar modelos disponibles
        if self.modelos_disponibles:
            print("   📁 Modelos disponibles:")
            count = 4
            for tipo, modelos in self.modelos_disponibles.items():
                for modelo in modelos[:3]:  # Máximo 3 por tipo
                    nombre = Path(modelo).name
                    print(f"{count}. 🔹 {nombre} ({tipo})")
                    count += 1
                    if count > 8:  # Máximo 8 opciones
                        break
                if count > 8:
                    break
        else:
            print("   ⚠️  No se encontraron modelos en directorio 'models/'")
        
        print()
        print("0. ❌ SALIR")
        print()
        
        while True:
            try:
                opcion = input("Selecciona una opción: ").strip()
                
                if opcion == '1':
                    return 'botellas', None
                elif opcion == '2':
                    return 'cajas', None
                elif opcion == '3':
                    return self._seleccionar_modelo_universal()
                elif opcion == '0':
                    print("👋 ¡Hasta luego!")
                    return None, None
                elif opcion.isdigit() and int(opcion) >= 4:
                    # Selección directa de modelo
                    return self._obtener_modelo_por_numero(int(opcion))
                else:
                    print("❌ Opción inválida. Intenta de nuevo.")
                    
            except KeyboardInterrupt:
                print("\n👋 ¡Hasta luego!")
                return None, None
    
    def _seleccionar_modelo_universal(self):
        """Seleccionar modelo para detector universal"""
        if not self.modelos_disponibles:
            print("❌ No hay modelos disponibles")
            return None, None
        
        print("\n🤖 SELECCIÓN DE MODELO IA:")
        print("="*40)
        
        modelos_lista = []
        count = 1
        
        for tipo, modelos in self.modelos_disponibles.items():
            for modelo in modelos:
                nombre = Path(modelo).name
                print(f"{count}. {nombre} ({tipo})")
                modelos_lista.append(modelo)
                count += 1
        
        print("0. Volver al menú principal")
        
        try:
            seleccion = input("\nSelecciona modelo: ").strip()
            
            if seleccion == '0':
                return self.mostrar_menu()
            elif seleccion.isdigit():
                idx = int(seleccion) - 1
                if 0 <= idx < len(modelos_lista):
                    return 'universal', modelos_lista[idx]
            
            print("❌ Selección inválida")
            return None, None
            
        except:
            return None, None
    
    def _obtener_modelo_por_numero(self, numero):
        """Obtener modelo por número del menú"""
        modelos_lista = []
        for tipo, modelos in self.modelos_disponibles.items():
            modelos_lista.extend(modelos)
        
        idx = numero - 4  # Ajustar índice (opciones 4+)
        if 0 <= idx < len(modelos_lista):
            return 'universal', modelos_lista[idx]
        
        return None, None
    
    def ejecutar_detector_clasico(self, tipo_objeto):
        """Ejecutar detector clásico (CV)"""
        if tipo_objeto not in self.detectores_clasicos:
            print(f"❌ Detector clásico '{tipo_objeto}' no disponible.")
            return False
        
        try:
            print(f"\n🚀 Iniciando detector clásico de {tipo_objeto.upper()}...")
            detector_class = self.detectores_clasicos[tipo_objeto]
            detector = detector_class()
            detector.ejecutar()
            return True
            
        except Exception as e:
            print(f"❌ Error ejecutando detector clásico: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def ejecutar_detector_universal(self, modelo_path, config_path=None):
        """Ejecutar detector universal (IA)"""
        try:
            if not os.path.exists(modelo_path):
                print(f"❌ Modelo no encontrado: {modelo_path}")
                return False
            
            print(f"\n🤖 Iniciando detector universal con IA...")
            print(f"📁 Modelo: {modelo_path}")
            
            detector = UniversalDetector(modelo_path, config_path)
            detector.ejecutar()
            return True
            
        except Exception as e:
            print(f"❌ Error ejecutando detector universal: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def ejecutar_con_argumentos(self, tipo_objeto, modelo_path=None, config_path=None):
        """Ejecutar basado en argumentos de línea de comandos"""
        if tipo_objeto == 'universal':
            if not modelo_path:
                print("❌ Modo universal requiere especificar --modelo")
                return False
            return self.ejecutar_detector_universal(modelo_path, config_path)
        else:
            return self.ejecutar_detector_clasico(tipo_objeto)
    
    def run(self, tipo_objeto=None, modelo_path=None, config_path=None):
        """Método principal de ejecución"""
        print("🎯 MENTOR MONITOR - Sistema de Detección Universal")
        print("Versión: 2.0.0 | Arquitectura: Clásica + IA Universal")
        
        # Ejecución con argumentos
        if tipo_objeto:
            return self.ejecutar_con_argumentos(tipo_objeto, modelo_path, config_path)
        
        # Menú interactivo
        while True:
            resultado = self.mostrar_menu()
            if resultado[0] is None:
                break
            
            tipo, modelo = resultado
            
            if tipo == 'universal':
                if modelo:
                    self.ejecutar_detector_universal(modelo, config_path)
                else:
                    print("❌ No se pudo obtener modelo")
            else:
                self.ejecutar_detector_clasico(tipo)

def main():
    """Función principal con argumentos expandidos"""
    parser = argparse.ArgumentParser(
        description='🎯 Mentor Monitor - Sistema de Detección Universal',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
🔥 EJEMPLOS DE USO:

📊 DETECCIÓN CLÁSICA (Computer Vision):
  python main.py                              # Menú interactivo
  python main.py --tipo botellas              # Detección clásica botellas
  python main.py --tipo cajas                 # Detección clásica cajas

🤖 DETECCIÓN UNIVERSAL (Inteligencia Artificial):
  python main.py --tipo universal --modelo models/yolo/detector.pt
  python main.py --tipo universal --modelo models/onnx/model.onnx
  python main.py --tipo universal --modelo models/tensorflow/model.h5
  python main.py --tipo universal --modelo models/pytorch/model.pth

🔧 CON CONFIGURACIÓN PERSONALIZADA:
  python main.py --tipo universal --modelo models/yolo/textiles.pt --config config/models_config.json

🔍 INFORMACIÓN Y UTILIDADES:
  python main.py --list-models                # Listar modelos disponibles
  python main.py --check-model <ruta>         # Verificar modelo
  python main.py --info                       # Información del sistema
        """
    )
    
    # Argumentos principales
    parser.add_argument(
        '--tipo', '-t',
        choices=['botellas', 'cajas', 'bottles', 'boxes', 'universal'],
        help='Tipo de detector: clásico (botellas/cajas) o universal (IA)'
    )
    
    parser.add_argument(
        '--modelo', '-m',
        help='Ruta al modelo de IA (requerido para tipo universal)'
    )
    
    parser.add_argument(
        '--config', '-c',
        help='Archivo de configuración personalizada'
    )
    
    # Utilidades
    parser.add_argument(
        '--list-models',
        action='store_true',
        help='Listar modelos disponibles'
    )
    
    parser.add_argument(
        '--check-model',
        help='Verificar información de un modelo específico'
    )
    
    parser.add_argument(
        '--info',
        action='store_true',
        help='Mostrar información del sistema'
    )
    
    parser.add_argument(
        '--version', '-v',
        action='version',
        version='Mentor Monitor 2.0.0 - Universal AI Detection System'
    )
    
    args = parser.parse_args()
    
    # Manejar utilidades
    if args.list_models:
        monitor = MentorMonitor()
        print("\n📁 MODELOS DISPONIBLES:")
        print("="*50)
        
        if monitor.modelos_disponibles:
            for tipo, modelos in monitor.modelos_disponibles.items():
                print(f"\n🔹 {tipo.upper()}:")
                for modelo in modelos:
                    size_mb = os.path.getsize(modelo) / (1024 * 1024)
                    print(f"   • {Path(modelo).name} ({size_mb:.1f} MB)")
        else:
            print("❌ No se encontraron modelos en directorio 'models/'")
            print("💡 Copia tus modelos a:")
            print("   models/yolo/     - Para modelos YOLO (.pt)")
            print("   models/onnx/     - Para modelos ONNX (.onnx)")
            print("   models/tensorflow/ - Para modelos TensorFlow (.h5, .pb)")
            print("   models/pytorch/  - Para modelos PyTorch (.pth)")
        
        return
    
    if args.check_model:
        from core.model_detector import UniversalModelDetector
        
        detector = UniversalModelDetector()
        summary = detector.get_model_summary(args.check_model)
        
        print(f"\n📋 INFORMACIÓN DEL MODELO: {args.check_model}")
        print("="*60)
        for key, value in summary.items():
            print(f"{key}: {value}")
        
        return
    
    if args.info:
        print("\n🎯 MENTOR MONITOR - INFORMACIÓN DEL SISTEMA")
        print("="*60)
        print("Versión: 2.0.0")
        print("Arquitectura: Híbrida (Clásica + IA Universal)")
        print()
        print("📊 DETECTORES CLÁSICOS:")
        print("   • Botellas - Computer Vision por cambios")
        print("   • Cajas - Computer Vision optimizado")
        print()
        print("🤖 DETECTOR UNIVERSAL:")
        print("   • YOLO (Ultralytics) - .pt, .pth")
        print("   • TensorFlow - .h5, .pb, SavedModel")
        print("   • ONNX - .onnx")
        print("   • PyTorch - .pth, .pkl")
        print()
        print("🔄 FUNCIONALIDADES:")
        print("   • Hot-swapping de modelos")
        print("   • Auto-detección de formato")
        print("   • Configuración dinámica")
        print("   • Compatibilidad total con MQTT/Node-RED")
        
        return
    
    # Validaciones
    if args.tipo == 'universal' and not args.modelo:
        parser.error("Modo universal requiere especificar --modelo")
    
    # Crear y ejecutar monitor
    monitor = MentorMonitor()
    monitor.run(args.tipo, args.modelo, args.config)

if __name__ == "__main__":
    main()