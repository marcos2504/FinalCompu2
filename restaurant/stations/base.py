import time
import os
import signal
from multiprocessing import Queue


class EstacionBase:
    """Clase base para todas las estaciones."""
    
    def __init__(self, nombre, queue_entrada, queue_salida):
        """
        Inicializa la estación.
        
        Args:
            nombre (str): Nombre de la estación
            queue_entrada (Queue): Cola de la que toma tareas
            queue_salida (Queue): Cola donde reporta completados
        """
        self.nombre = nombre
        self.queue_entrada = queue_entrada
        self.queue_salida = queue_salida
        self.pid = os.getpid()
    
    def log(self, mensaje):
        """Imprime un mensaje con formato."""
        timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
        print(f"[{timestamp}] [{self.nombre}] PID:{self.pid} - {mensaje}")
    
    def procesar_item(self, item):
        """
        Procesa un item. Debe ser implementado por cada estación.
        
        Args:
            item (str): Item a procesar
        
        Returns:
            int: Tiempo que tomó procesarlo (segundos)
        """
        raise NotImplementedError("Cada estación debe implementar procesar_item()")
    
    def ejecutar(self):
        """
        Bucle principal de la estación (corre en el proceso hijo).

        Patrón: bucle infinito bloqueante en queue.get().
          - queue_entrada.get() bloquea hasta que el padre publique una tarea.
          - None es la señal de terminación (poison pill pattern).
          - Al completar cada item:
              a) Envía SIGUSR1 al proceso padre (IPC por señales).
              b) Pone el resultado en queue_salida (IPC por Queue).
          - El padre puede rastrear cuántos items terminaron contando
            los mensajes en queue_salida.
        """
        self.log(f"Estación iniciada")
        
        while True:
            try:
                # Obtener tarea de la cola (bloquea hasta que haya una)
                tarea = self.queue_entrada.get()
                
                # Verificar si es señal de terminación
                if tarea is None:
                    self.log("Señal de terminación recibida")
                    break
                
                # Extraer datos de la tarea
                item = tarea.get('item')
                pedido_id = tarea.get('pedido_id', 'unknown')
                parent_pid = tarea.get('parent_pid')
                
                self.log(f"Procesando: {item} (Pedido: {pedido_id})")
                
                # Procesar el item
                tiempo = self.procesar_item(item)
                
                self.log(f"✓ Completado: {item} ({tiempo}s)")
                
                # SINCRONIZACIÓN con SIGNALS: Enviar SIGUSR1 al proceso padre
                if parent_pid:
                    try:
                        os.kill(parent_pid, signal.SIGUSR1)
                        self.log(f"📡 SIGNAL SIGUSR1 enviada al padre (PID:{parent_pid})")
                    except ProcessLookupError:
                        self.log(f"⚠️  Proceso padre no encontrado (PID:{parent_pid})")
                
                # Reportar que terminó (vía Queue también)
                self.queue_salida.put({
                    'estacion': self.nombre,
                    'item': item,
                    'pedido_id': pedido_id,
                    'estado': 'LISTO'
                })
                
            except Exception as e:
                self.log(f"✗ Error procesando tarea: {e}")
        
        self.log("Estación detenida")
