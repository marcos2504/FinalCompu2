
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
from common.utils import configurar_logging, crear_socket_servidor, conectar_socket_cliente


def obtener_host_restaurante(nombre, puerto_default):
    """
    Obtiene el host del restaurante desde variables de entorno o usa localhost.
    
    Soporta Docker usando nombres de servicio (burger_king, mcdonalds, kfc)
    o localhost para ejecución local.
    """
    env_var = f"{nombre}_HOST"
    return os.environ.get(env_var, 'localhost')


class MallServer:
    """
    Servidor central que gestiona pedidos y los enruta a restaurantes.

    Actúa como intermediario (proxy) en la cadena:
        Cliente → [MallServer] → RestauranteServer
    """
    
    def __init__(self, host='0.0.0.0', port=5000):
        """
        Inicializa el servidor del Mall.
        
        Args:
            host (str): Host para escuchar conexiones
            port (int): Puerto para escuchar conexiones
        """
        self.host = host
        self.port = port
        self.logger = configurar_logging('MallServer')
        
        # Mapeo de restaurantes a sus direcciones (host, port)
        self.restaurantes = {
            'BURGER_KING': (obtener_host_restaurante('BURGER_KING', 5001), 5001),
            'MCDONALDS': (obtener_host_restaurante('MCDONALDS', 5002), 5002),
            'KFC': (obtener_host_restaurante('KFC', 5003), 5003),
        }
        
        self.socket = None
        self.running = False
    
    def iniciar(self):
        """Inicia el servidor TCP y comienza a escuchar conexiones."""
        try:
            # Crear socket TCP con soporte dual-stack (IPv4/IPv6)
            self.socket, familia, host_real, port_real = crear_socket_servidor(self.host, self.port)
            self.socket.listen(5)
            
            self.running = True
            familia_str = "IPv6 (dual-stack)" if familia == socket.AF_INET6 else "IPv4"
            self.logger.info(f"Mall Server iniciado en {host_real}:{port_real} ({familia_str})")
            self.logger.info(f"Restaurantes disponibles: {list(self.restaurantes.keys())}")
            
            print(f"\n{'='*70}")
            print(f"  SERVIDOR MALL ACTIVO")
            print(f"  Escuchando en: {host_real}:{port_real} ({familia_str})")
            print(f"  Restaurantes configurados:")
            for nombre, (host, port) in self.restaurantes.items():
                print(f"    - {nombre}: {host}:{port}")
            print(f"{'='*70}\n")
            
            # Bucle principal: aceptar conexiones
            while self.running:
                try:
                    client_socket, client_address = self.socket.accept()
                    self.logger.info(f"Nueva conexión desde {client_address}")
                    
                    # --- THREADING: un thread por cliente ---
                    # Cada cliente conectado obtiene su propio thread.
                    # Esto permite manejar múltiples clientes simultáneamente.
                    # daemon=True: el thread muere cuando el proceso principal muere,
                    # evitando que threads huérfanos bloqueen el cierre del servidor.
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
    
    def enrutar_a_restaurante(self, restaurante, mesa, items):
        """
        Envía el pedido al restaurante correspondiente y espera confirmación.
        
        Args:
            restaurante (str): Nombre del restaurante
            mesa (str): Número de mesa
            items (list): Items del pedido
        
        Returns:
            bool: True si el restaurante confirmó el pedido, False en caso contrario
        """
        # Verificar que el restaurante existe
        if restaurante not in self.restaurantes:
            self.logger.error(f"Restaurante '{restaurante}' no encontrado")
            self.logger.info(f"Restaurantes disponibles: {list(self.restaurantes.keys())}")
            return False
        
        host, port = self.restaurantes[restaurante]
        
        try:
            # Conectar al restaurante con soporte dual-stack
            self.logger.info(f"Conectando a {restaurante} en {host}:{port}...")
            rest_socket = conectar_socket_cliente(host, port)
            
            # Enviar pedido
            mensaje = crear_mensaje_pedido(restaurante, mesa, items)
            enviar_mensaje(rest_socket, mensaje)
            self.logger.info(f"Pedido enviado a {restaurante}")
            
            # Esperar confirmación del restaurante
            self.logger.info(f"Esperando confirmación de {restaurante}...")
            respuesta_str = recibir_mensaje(rest_socket)
            
            if not respuesta_str:
                self.logger.error(f"No se recibió respuesta de {restaurante}")
                return False
            
            # Parsear respuesta
            respuesta = parsear_mensaje(respuesta_str)
            
            if respuesta and respuesta.get('estado') == 'LISTO':
                self.logger.info(f"✓ Confirmación recibida de {restaurante}")
                return True
            else:
                self.logger.error(f"✗ Respuesta negativa de {restaurante}: {respuesta}")
                return False
            
        except ConnectionRefusedError:
            self.logger.error(f"No se pudo conectar a {restaurante} en {host}:{port}")
            self.logger.error(f"Asegúrate de que el servidor de {restaurante} esté ejecutándose")
            return False
        except Exception as e:
            self.logger.error(f"Error comunicándose con {restaurante}: {e}")
            return False
        finally:
            try:
                rest_socket.close()
            except:
                pass
    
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
        default='::',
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

