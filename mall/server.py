"""
Servidor Central del Mall (Food Court).
Recibe pedidos de clientes y los enruta a los restaurantes correspondientes.

Uso:
    python server.py --port 5000
"""

import socket
import threading
import argparse
import sys
import os

# Agregar el directorio padre al path para importar common
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from common.protocol import (
    parsear_mensaje,
    enviar_mensaje,
    recibir_mensaje,
    crear_mensaje_respuesta,
    crear_mensaje_pedido
)
from common.utils import configurar_logging


class MallServer:
    
    def __init__(self, host='0.0.0.0', port=5000):
       
        self.host = host
        self.port = port
        self.logger = configurar_logging('MallServer')
        self.socket = None
        self.running = False
    
    def iniciar(self):
        
        try:
            # Crear socket TCP
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.bind((self.host, self.port))
            self.socket.listen(5)
            
            self.running = True
            self.logger.info(f"Mall Server iniciado en {self.host}:{self.port}")
            self.logger.info(f"Restaurantes disponibles: {list(self.restaurantes.keys())}")
            
            print(f"\n{'='*70}")
            print(f"  SERVIDOR MALL ACTIVO")
            print(f"  Escuchando en: {self.host}:{self.port}")
            print(f"  Restaurantes configurados:")
            for nombre, (host, port) in self.restaurantes.items():
                print(f"    - {nombre}: {host}:{port}")
            print(f"{'='*70}\n")
            
            # Bucle principal: aceptar conexiones
            while self.running:
                try:
                    client_socket, client_address = self.socket.accept()
                    self.logger.info(f"Nueva conexión desde {client_address}")
                    
                    # Crear thread para manejar este cliente
                    client_thread = threading.Thread(
                        target=self.manejar_cliente,
                        args=(client_socket, client_address)
                    )
                    client_thread.daemon = True
                    client_thread.start()
                    
                except KeyboardInterrupt:
                    self.logger.info("Recibida señal de interrupción")
                    break
                except Exception as e:
                    if self.running:
                        self.logger.error(f"Error aceptando conexión: {e}")
        
        finally:
            self.detener()
    
    def manejar_cliente(self, client_socket, client_address):
        """
        Maneja la conexión de un cliente (ejecutado en un thread separado).
        
        Args:
            client_socket: Socket del cliente
            client_address: Dirección del cliente
        """
        try:
            # Recibir mensaje del cliente
            mensaje_str = recibir_mensaje(client_socket)
            
            if not mensaje_str:
                self.logger.warning(f"Conexión cerrada por {client_address}")
                return
            
            # Parsear mensaje
            mensaje = parsear_mensaje(mensaje_str)
            
            if not mensaje or mensaje.get('tipo') != 'PEDIDO':
                self.logger.error(f"Mensaje inválido de {client_address}")
                respuesta = crear_mensaje_respuesta('ERROR', 'Formato de mensaje inválido')
                enviar_mensaje(client_socket, respuesta)
                return
            
            # Extraer datos del pedido
            restaurante = mensaje.get('restaurante')
            mesa = mensaje.get('mesa')
            items = mensaje.get('items')
            
            self.logger.info(f"Pedido recibido de {client_address}: "
                           f"Restaurante={restaurante}, Mesa={mesa}, Items={items}")
            
            # Enrutar al restaurante correspondiente
            exito = self.enrutar_a_restaurante(restaurante, mesa, items)
            
            # Enviar respuesta al cliente
            if exito:
                respuesta = crear_mensaje_respuesta(
                    'LISTO',
                    f'Pedido completado para mesa {mesa}'
                )
                self.logger.info(f"Pedido completado para {client_address}")
            else:
                respuesta = crear_mensaje_respuesta(
                    'ERROR',
                    f'No se pudo completar el pedido'
                )
                self.logger.error(f"Error procesando pedido de {client_address}")
            
            enviar_mensaje(client_socket, respuesta)
            
        except Exception as e:
            self.logger.error(f"Error manejando cliente {client_address}: {e}")
            try:
                respuesta = crear_mensaje_respuesta('ERROR', str(e))
                enviar_mensaje(client_socket, respuesta)
            except:
                pass
        
        finally:
            client_socket.close()
    
   
    def detener(self):
        """Detiene el servidor."""
        self.logger.info("Deteniendo servidor del Mall...")
        self.running = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass


def main():
    """Función principal del servidor."""
    parser = argparse.ArgumentParser(
        description='Servidor Central del Mall (Food Court)',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--host',
        type=str,
        default='0.0.0.0',
        help='Host para escuchar conexiones (default: 0.0.0.0)'
    )
    
    parser.add_argument(
        '--port', '-p',
        type=int,
        default=5000,
        help='Puerto para escuchar conexiones (default: 5000)'
    )
    
    args = parser.parse_args()
    
    # Crear e iniciar servidor
    servidor = MallServer(host=args.host, port=args.port)
    
    try:
        servidor.iniciar()
    except KeyboardInterrupt:
        print("\n\nServidor interrumpido por el usuario")
    finally:
        servidor.detener()


if __name__ == '__main__':
    main()