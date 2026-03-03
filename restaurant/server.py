import socket
import argparse
import sys
import os
import uuid
import time
import asyncio
from multiprocessing import Process, Queue

# Agregar el directorio padre al path para importar common
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from common.protocol import (
    parsear_mensaje,
    enviar_mensaje,
    recibir_mensaje,
    crear_mensaje_respuesta
)
from common.utils import configurar_logging, crear_socket_servidor

# Importar workers de las estaciones
from restaurant.stations.cocina import worker_cocina
from restaurant.stations.papas import worker_papas
from restaurant.stations.bebidas import worker_bebidas


class RestauranteServer:
    """
    Servidor del restaurante que coordina estaciones mediante multiprocessing.

    Atributos clave:
      queue_cocina / queue_papas / queue_bebidas:
            Colas de entrada para cada estación (COMANDERA → ESTACIÓN).
      queue_resultados:
            Cola de salida compartida donde todas las estaciones reportan
            sus resultados (ESTACIÓN → COMANDERA).
    """
    
    def __init__(self, nombre, host='0.0.0.0', port=5001):
        """
        Inicializa el servidor del restaurante.
        
        Args:
            nombre (str): Nombre del restaurante
            host (str): Host para escuchar conexiones
            port (int): Puerto para escuchar conexiones
        """
        self.nombre = nombre
        self.host = host
        self.port = port
        self.logger = configurar_logging(f'Restaurante-{nombre}')
        
        # Colas IPC para comunicación con estaciones
        self.queue_cocina = Queue()
        self.queue_papas = Queue()
        self.queue_bebidas = Queue()
        self.queue_resultados = Queue()
        
        # Procesos de las estaciones
        self.procesos = []
        
        # Mapeo de items a estaciones
        # En un sistema real esto podría venir de configuración
        self.asignacion_estaciones = {
            'cocina': ['hamburguesa', 'big_mac', 'whopper', 'pollo', 'nuggets'],
            'papas': ['papas', 'papas_fritas', 'aros_cebolla', 'ensalada'],
            'bebidas': ['bebida', 'coca', 'sprite', 'fanta', 'agua', 'jugo', 
                       'licuado', 'cafe', 'helado']
        }
        
        self.socket = None
        self.running = False
    
    def iniciar_estaciones(self):
        """
        Lanza los procesos de las estaciones con multiprocessing.Process.

        Cada estación es un proceso independiente (fork del padre).
        Los procesos hijo reciben las colas IPC como argumentos: al hacer
        fork, Python serializa (pickle) las Queues para que el hijo pueda
        usar los mismos extremos del pipe subyacente.

        Por qué Process y no Thread para las estaciones:
          - Paralelismo real en múltiples núcleos (sin GIL).
          - Aislamiento de memoria: un error en una estación no corrompe al padre.
          - Representación más fiel del modelo real (empleados distintos).
        """
        self.logger.info("Iniciando estaciones...")
        
        # Crear y lanzar proceso de Cocina
        proceso_cocina = Process(
            target=worker_cocina,
            args=(self.queue_cocina, self.queue_resultados),
            name='Estacion-Cocina'
        )
        proceso_cocina.start()
        self.procesos.append(proceso_cocina)
        
        # Crear y lanzar proceso de Papas
        proceso_papas = Process(
            target=worker_papas,
            args=(self.queue_papas, self.queue_resultados),
            name='Estacion-Papas'
        )
        proceso_papas.start()
        self.procesos.append(proceso_papas)
        
        # Crear y lanzar proceso de Bebidas
        proceso_bebidas = Process(
            target=worker_bebidas,
            args=(self.queue_bebidas, self.queue_resultados),
            name='Estacion-Bebidas'
        )
        proceso_bebidas.start()
        self.procesos.append(proceso_bebidas)
        
        self.logger.info(f"Estaciones iniciadas: {len(self.procesos)} procesos activos")
    
    def detener_estaciones(self):
        """Detiene todos los procesos de las estaciones."""
        self.logger.info("Deteniendo estaciones...")
        
        # Enviar señal de terminación a cada estación
        self.queue_cocina.put(None)
        self.queue_papas.put(None)
        self.queue_bebidas.put(None)
        
        # Esperar a que terminen
        for proceso in self.procesos:
            proceso.join(timeout=5)
            if proceso.is_alive():
                self.logger.warning(f"Proceso {proceso.name} no terminó, forzando...")
                proceso.terminate()
        
        self.logger.info("Estaciones detenidas")
    
    def asignar_estacion(self, item):
        """
        Determina a qué estación debe ir un item.
        
        Args:
            item (str): Item a asignar
        
        Returns:
            str: Nombre de la estación ('cocina', 'papas' o 'bebidas')
        """
        item_lower = item.lower()
        
        # Buscar en cada categoría
        for estacion, items_lista in self.asignacion_estaciones.items():
            if item_lower in items_lista:
                return estacion
        
        # Default: cocina
        return 'cocina'
    
    async def procesar_pedido_async(self, pedido):
        """
        Procesa un pedido de forma asíncrona dividiéndolo en subtareas.

        Diseño asyncio + multiprocessing
        ----------------------------------
        - Esta función es una COROUTINE (async def): puede ser suspendida
          con 'await' sin bloquear el event loop.
        - Queue.get() es bloqueante (espera hasta que haya un resultado).
          Si lo llamáramos directamente desde una coroutine BLOQUEARÍA el
          event loop y ningún otro pedido podría avanzar.
        - Solución: run_in_executor(None, queue.get) corre Queue.get() en
          un thread del ThreadPoolExecutor. La coroutine se suspende con
          'await' hasta que ese thread devuelve el resultado, liberando el
          event loop para otros pedidos.

        Args:
            pedido (dict): Diccionario con los datos del pedido

        Returns:
            bool: True si se procesó exitosamente
        """
        try:
            mesa = pedido.get('mesa')
            items = pedido.get('items', [])
            pedido_id = str(uuid.uuid4())[:8]  # ID único corto para el pedido
            
            self.logger.info(f"[ASYNCIO] Procesando pedido {pedido_id}: Mesa={mesa}, Items={items}")
            
            # Dividir el pedido en tareas y encolarlas
            tareas_totales = len(items)
            tareas_encoladas = 0
            
            for item in items:
                estacion = self.asignar_estacion(item)
                
                tarea = {
                    'pedido_id': pedido_id,
                    'mesa': mesa,
                    'item': item
                }
                
                # Encolar en la estación correspondiente (Queue es thread-safe)
                if estacion == 'cocina':
                    self.queue_cocina.put(tarea)
                elif estacion == 'papas':
                    self.queue_papas.put(tarea)
                elif estacion == 'bebidas':
                    self.queue_bebidas.put(tarea)
                
                tareas_encoladas += 1
                self.logger.info(f"  - {item} → {estacion.upper()}")
            
            # ASYNCIO: Esperar resultados sin bloquear event loop
            self.logger.info(f"[ASYNCIO] Esperando {tareas_totales} items...")
            completadas_queue = 0
            
            # Usar run_in_executor para operaciones bloqueantes
            loop = asyncio.get_event_loop()
            
            while completadas_queue < tareas_totales:
                # Queue.get() es bloqueante, ejecutarlo en thread pool
                resultado = await loop.run_in_executor(
                    None,  # Default executor
                    self.queue_resultados.get
                )
                
                # Filtrar solo los resultados de ESTE pedido
                if resultado.get('pedido_id') == pedido_id:
                    estacion = resultado.get('estacion')
                    item = resultado.get('item')
                    
                    completadas_queue += 1
                    self.logger.info(f"  [{completadas_queue}/{tareas_totales}] ✓ {item} ({estacion})")
                else:
                    # Resultado de otro pedido, devolverlo a la cola
                    # (En producción usaríamos colas separadas por pedido)
                    self.queue_resultados.put(resultado)
                    await asyncio.sleep(0.01)  # Yield control
            
            self.logger.info(f"✓ [ASYNCIO] Pedido {pedido_id} COMPLETADO (Mesa {mesa})")
            return True
            
        except Exception as e:
            self.logger.error(f"Error procesando pedido: {e}")
            return False
    
    async def manejar_cliente_async(self, client_socket, client_address):
        """
        Maneja un cliente de forma asíncrona en una coroutine.
        
        Args:
            client_socket: Socket del cliente
            client_address: Dirección del cliente
        """
        try:
            # Ejecutar I/O bloqueante en executor
            loop = asyncio.get_event_loop()
            mensaje_str = await loop.run_in_executor(
                None,
                recibir_mensaje,
                client_socket
            )
            
            if not mensaje_str:
                self.logger.warning(f"[ASYNCIO] Conexión cerrada sin mensaje")
                client_socket.close()
                return
            
            # Parsear pedido
            pedido = parsear_mensaje(mensaje_str)
            
            if not pedido:
                self.logger.error("[ASYNCIO] Mensaje inválido")
                respuesta = crear_mensaje_respuesta('ERROR', 'Formato inválido')
                enviar_mensaje(client_socket, respuesta)
                client_socket.close()
                return
            
            # Procesar pedido asíncronamente (permite otros pedidos en paralelo)
            exito = await self.procesar_pedido_async(pedido)
            
            # Enviar respuesta
            if exito:
                respuesta = crear_mensaje_respuesta('LISTO', f'Pedido completado en {self.nombre}')
            else:
                respuesta = crear_mensaje_respuesta('ERROR', 'Error procesando pedido')
            
            await loop.run_in_executor(
                None,
                enviar_mensaje,
                client_socket,
                respuesta
            )
            client_socket.close()
            
        except Exception as e:
            self.logger.error(f"[ASYNCIO] Error manejando cliente: {e}")
            try:
                client_socket.close()
            except:
                pass
    
    async def aceptar_conexiones_async(self):
        """Loop asíncrono para aceptar conexiones."""
        loop = asyncio.get_event_loop()
        
        while self.running:
            try:
                # accept() es bloqueante, ejecutar en executor
                client_socket, client_address = await loop.run_in_executor(
                    None,
                    self.socket.accept
                )
                
                self.logger.info(f"[ASYNCIO] Conexión recibida de {client_address}")
                
                # Crear task asíncrona (no bloquea)
                asyncio.create_task(self.manejar_cliente_async(client_socket, client_address))
                
            except Exception as e:
                if self.running:
                    self.logger.error(f"[ASYNCIO] Error aceptando conexión: {e}")
    
    def iniciar(self):
        """Inicia el servidor TCP del restaurante con asyncio."""
        try:
            # Iniciar las estaciones primero
            self.iniciar_estaciones()
            
            # Crear socket TCP con soporte dual-stack (IPv4/IPv6)
            self.socket, familia, host_real, port_real = crear_socket_servidor(self.host, self.port)
            self.socket.listen(5)
            # Socket bloqueante: accept() se delega a run_in_executor.
            # No necesita setblocking(False); el thread del pool espera
            # bloqueado en accept() mientras el event loop sigue libre.
            
            self.running = True
            familia_str = "IPv6 (dual-stack)" if familia == socket.AF_INET6 else "IPv4"
            self.logger.info(f"Restaurante {self.nombre} iniciado en {host_real}:{port_real} ({familia_str})")
            
            print(f"\n{'='*70}")
            print(f"  RESTAURANTE: {self.nombre}")
            print(f"  Escuchando en: {host_real}:{port_real} ({familia_str})")
            print(f"  Modo: ASYNCIO (concurrencia sin threads)")
            print(f"  Estaciones activas: {len(self.procesos)}")
            print(f"{'='*70}\n")
            
            # Iniciar event loop de asyncio
            try:
                asyncio.run(self.aceptar_conexiones_async())
            except KeyboardInterrupt:
                self.logger.info("[ASYNCIO] Recibida señal de interrupción")

        
        finally:
            self.detener()
    
    def detener(self):
        """Detiene el servidor y las estaciones."""
        self.logger.info(f"Deteniendo restaurante {self.nombre}...")
        self.running = False
        
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        
        self.detener_estaciones()


def main():
    """Función principal del servidor."""
    parser = argparse.ArgumentParser(
        description='Servidor de Restaurante (Comandera)',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--nombre', '-n',
        type=str,
        required=True,
        help='Nombre del restaurante (ej: BURGER_KING, MCDONALDS, KFC)'
    )
    
    parser.add_argument(
        '--host',
        type=str,
        default='::',
        help='Host para escuchar conexiones (default: :: - dual-stack IPv4/IPv6)'
    )
    
    parser.add_argument(
        '--port', '-p',
        type=int,
        required=True,
        help='Puerto para escuchar conexiones'
    )
    
    args = parser.parse_args()
    
    # Crear e iniciar servidor
    servidor = RestauranteServer(nombre=args.nombre, host=args.host, port=args.port)
    
    try:
        servidor.iniciar()
    except KeyboardInterrupt:
        print("\n\nServidor interrumpido por el usuario")
    finally:
        servidor.detener()


if __name__ == '__main__':
    main()
