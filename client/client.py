import socket
import argparse
import sys
import os

# Agregar el directorio padre al path para importar common
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from common.protocol import (
    crear_mensaje_pedido,
    enviar_mensaje,
    recibir_mensaje,
    parsear_mensaje
)
from common.utils import configurar_logging, conectar_socket_cliente


class Cliente:
    """Cliente que se conecta al Mall para realizar pedidos."""
    
    def __init__(self, host=None, port=None):
        """
        Inicializa el cliente.
        
        Args:
            host (str): Host del servidor del Mall (usa MALL_HOST env o 'localhost')
            port (int): Puerto del servidor del Mall (usa MALL_PORT env o 5000)
        """
        self.host = host or os.environ.get('MALL_HOST', 'localhost')
        self.port = port or int(os.environ.get('MALL_PORT', 5000))
        self.logger = configurar_logging('Cliente')
    
    def realizar_pedido(self, restaurante, mesa, items):
        """
        Realiza un pedido al Mall.
        
        Args:
            restaurante (str): Nombre del restaurante
            mesa (str): Número de mesa
            items (list): Lista de items a pedir
        
        Returns:
            bool: True si el pedido fue exitoso, False en caso contrario
        """
        try:
            # Crear socket TCP con soporte dual-stack (IPv4/IPv6)
            self.logger.info(f"Conectando al Mall en {self.host}:{self.port}...")
            sock = conectar_socket_cliente(self.host, self.port)
            
            self.logger.info(f"Conexión establecida con el Mall")
            
            # Crear y enviar mensaje de pedido
            mensaje = crear_mensaje_pedido(restaurante, mesa, items)
            self.logger.info(f"Enviando pedido: Restaurante={restaurante}, Mesa={mesa}, Items={items}")
            enviar_mensaje(sock, mensaje)
            
            # Esperar respuesta
            self.logger.info("Esperando confirmación del Mall...")
            respuesta_str = recibir_mensaje(sock)
            
            if not respuesta_str:
                self.logger.error("No se recibió respuesta del Mall")
                return False
            
            # Parsear respuesta
            respuesta = parsear_mensaje(respuesta_str)
            
            if respuesta and respuesta.get('estado') == 'LISTO':
                self.logger.info(f"✓ PEDIDO COMPLETADO: {respuesta.get('mensaje', '')}")
                print(f"\n{'='*60}")
                print(f"  PEDIDO LISTO PARA RETIRAR EN MESA {mesa}")
                print(f"  Restaurante: {restaurante}")
                print(f"  Items: {', '.join(items)}")
                print(f"{'='*60}\n")
                return True
            else:
                estado = respuesta.get('estado', 'DESCONOCIDO') if respuesta else 'ERROR'
                mensaje_error = respuesta.get('mensaje', 'Sin detalles') if respuesta else 'Sin respuesta'
                self.logger.error(f"✗ Error en pedido: {estado} - {mensaje_error}")
                return False
            
        except ConnectionRefusedError:
            self.logger.error(f"No se pudo conectar al Mall en {self.host}:{self.port}")
            self.logger.error("Asegúrate de que el servidor del Mall esté ejecutándose")
            return False
        except Exception as e:
            self.logger.error(f"Error realizando pedido: {e}")
            return False
        finally:
            try:
                sock.close()
            except:
                pass


def main():
    """Función principal del cliente."""
    # Configurar argparse
    parser = argparse.ArgumentParser(
        description='Cliente de pedidos para Food Court',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  python client.py --restaurante BURGER_KING --mesa 5 --items hamburguesa papas bebida
  python client.py -r MCDONALDS -m 10 -i big_mac papas coca
  python client.py -r KFC -m 3 -i pollo ensalada
        """
    )
    
    parser.add_argument(
        '--restaurante', '-r',
        type=str,
        required=True,
        help='Nombre del restaurante (ej: BURGER_KING, MCDONALDS, KFC)'
    )
    
    parser.add_argument(
        '--mesa', '-m',
        type=str,
        required=True,
        help='Número de mesa'
    )
    
    parser.add_argument(
        '--items', '-i',
        nargs='+',
        required=True,
        help='Items del pedido (separados por espacios)'
    )
    
    parser.add_argument(
        '--host',
        type=str,
        default='localhost',
        help='Host del servidor del Mall (default: localhost)'
    )
    
    parser.add_argument(
        '--port',
        type=int,
        default=5000,
        help='Puerto del servidor del Mall (default: 5000)'
    )
    
    args = parser.parse_args()
    
    # Crear cliente y realizar pedido
    cliente = Cliente(host=args.host, port=args.port)
    exito = cliente.realizar_pedido(args.restaurante, args.mesa, args.items)
    
    # Retornar código de salida apropiado
    sys.exit(0 if exito else 1)


if __name__ == '__main__':
    main()
