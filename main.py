# 🎯 Orquestador principal
#!/usr/bin/env python3
"""
main.py - Orquestador principal del sistema Mentor Monitor
Permite elegir entre detección de botellas, cajas o YOLO general
"""

import sys
import argparse

from core.bottle_detector import BottleDetector
from core.box_detector import BoxDetector
from core.yolo_detector import YOLODetector


class MentorMonitor:
    def __init__(self):
        self.detectores_disponibles = {
            'botellas': BottleDetector,
            'cajas': BoxDetector,
            'bottles': BottleDetector,  # Alias en inglés
            'boxes': BoxDetector,       # Alias en inglés
            'yolo': YOLODetector        # 🚀 Nuevo detector YOLO
        }

    def mostrar_menu(self):
        """Mostrar menú interactivo"""
        print("\n" + "=" * 60)
        print("🎯 MENTOR MONITOR - SISTEMA DE DETECCIÓN")
        print("=" * 60)
        print("Selecciona el tipo de objeto a detectar:\n")
        print("1. 🍶 BOTELLAS - Detección rápida y precisa")
        print("2. 📦 CAJAS - Detección de cajas 40x20x28cm")
        print("3. 🤖 YOLO - Detección general (80 clases COCO)")
        print("4. ❌ SALIR\n")

        while True:
            try:
                opcion = input("Selecciona una opción (1-4): ").strip()
                if opcion == '1':
                    return 'botellas'
                elif opcion == '2':
                    return 'cajas'
                elif opcion == '3':
                    return 'yolo'
                elif opcion == '4':
                    print("👋 ¡Hasta luego!")
                    return None
                else:
                    print("❌ Opción inválida. Por favor selecciona 1-4.")
            except KeyboardInterrupt:
                print("\n👋 ¡Hasta luego!")
                return None

    def ejecutar_detector(self, tipo_objeto):
        """Ejecutar el detector especificado"""
        if tipo_objeto not in self.detectores_disponibles:
            print(f"❌ Tipo de detector '{tipo_objeto}' no disponible.")
            print(f"Detectores disponibles: {list(self.detectores_disponibles.keys())}")
            return False

        try:
            print(f"\n🚀 Iniciando detector de {tipo_objeto.upper()}...")
            detector_class = self.detectores_disponibles[tipo_objeto]
            detector = detector_class()
            detector.ejecutar()
            return True
        except Exception as e:
            print(f"❌ Error al ejecutar detector de {tipo_objeto}: {e}")
            import traceback
            traceback.print_exc()
            return False

    def run(self, tipo_objeto=None):
        """Método principal de ejecución"""
        print("🎯 MENTOR MONITOR - Sistema de Detección Inteligente")
        print("Versión: 1.1.0 | Arquitectura modular con YOLOv8")

        # Si no se especifica tipo, mostrar menú
        if tipo_objeto is None:
            tipo_objeto = self.mostrar_menu()

        if tipo_objeto is None:
            return

        # Ejecutar detector
        self.ejecutar_detector(tipo_objeto)


def main():
    """Función principal con argumentos de línea de comandos"""
    parser = argparse.ArgumentParser(
        description='🎯 Mentor Monitor - Sistema de Detección',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  python main.py                    # Menú interactivo
  python main.py --tipo botellas    # Detección de botellas directa
  python main.py --tipo cajas       # Detección de cajas directa
  python main.py --tipo yolo        # YOLO detección general (80 clases)
        """
    )

    parser.add_argument(
        '--tipo', '-t',
        choices=['botellas', 'cajas', 'bottles', 'boxes', 'yolo'],
        help='Tipo de objeto a detectar'
    )

    parser.add_argument(
        '--version', '-v',
        action='version',
        version='Mentor Monitor 1.1.0'
    )

    args = parser.parse_args()

    # Crear y ejecutar monitor
    monitor = MentorMonitor()
    monitor.run(args.tipo)


import argparse

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tipo", type=str, required=True, help="Tipo de detector: yolo, haar, etc.")
    args = parser.parse_args()

    if args.tipo == "yolo":
        print("Usando YOLO")
        # aquí va tu código YOLO
    else:
        print("Otro detector seleccionado")

