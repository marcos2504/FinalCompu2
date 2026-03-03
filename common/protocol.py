"""
Protocolo de comunicación para el sistema de Food Court.
Define el formato de mensajes entre cliente-mall-restaurante.
"""

import json


# Constantes del protocolo
BUFFER_SIZE = 4096  # Tamaño del buffer de lectura por recv()
ENCODING = 'utf-8'  # Codificación de texto


def crear_mensaje_pedido(restaurante, mesa, items):
    """
    Crea un mensaje de pedido en formato JSON.
    
    Args:
        restaurante (str): Nombre del restaurante
        mesa (str): Número de mesa
        items (list): Lista de items del pedido
    
    Returns:
        str: Mensaje JSON serializado
    """
    mensaje = {
        'tipo': 'PEDIDO',
        'restaurante': restaurante,
        'mesa': mesa,
        'items': items
    }
    return json.dumps(mensaje)


def crear_mensaje_respuesta(estado, mensaje=""):
    """
    Crea un mensaje de respuesta.
    
    Args:
        estado (str): LISTO, ERROR, etc.
        mensaje (str): Mensaje adicional opcional
    
    Returns:
        str: Mensaje JSON serializado
    """
    respuesta = {
        'tipo': 'RESPUESTA',
        'estado': estado,
        'mensaje': mensaje
    }
    return json.dumps(respuesta)


def parsear_mensaje(data):
    """
    Parsea un mensaje JSON recibido.
    
    Args:
        data (str): String JSON
    
    Returns:
        dict: Diccionario con el mensaje parseado
    """
    try:
        return json.loads(data)
    except json.JSONDecodeError as e:
        print(f"Error parseando mensaje: {e}")
        return None


def enviar_mensaje(socket, mensaje):
    """
    Envía un mensaje por socket TCP.

    Usa sendall() en vez de send() para garantizar que todos los bytes
    llegan al destino. send() puede enviar solo una parte del buffer en
    sistemas con poca memoria o en condiciones de red saturada.

    El '\n' es el delimitador de fin de mensaje definido por el protocolo.

    Args:
        socket: Socket TCP conectado
        mensaje (str): Mensaje JSON a enviar
    """
    try:
        # Agregar delimitador y codificar a bytes (TCP trabaja con bytes, no str)
        data = (mensaje + '\n').encode(ENCODING)
        socket.sendall(data)   # sendall garantiza que se envían TODOS los bytes
    except Exception as e:
        print(f"Error enviando mensaje: {e}")
        raise


def recibir_mensaje(socket):
    """
    Recibe un mensaje por socket TCP.

    Como TCP es un protocolo de STREAM (no de mensajes), los datos pueden
    llegar fragmentados en múltiples llamadas a recv(). Este bucle acumula
    los fragmentos en un buffer hasta detectar el delimitador '\n', que
    marca el fin del mensaje completo.

    Casos que maneja:
      1. Mensaje corto: llega en un solo recv()
      2. Mensaje largo: se fragmenta en varios recv()
      3. Conexión cerrada: recv() devuelve b'' (string vacío)

    Args:
        socket: Socket TCP conectado

    Returns:
        str: Mensaje JSON recibido (sin el delimitador) o None si se cerró la conexión
    """
    try:
        buffer = ""
        while True:
            chunk = socket.recv(BUFFER_SIZE).decode(ENCODING)
            if not chunk:
                # recv() devuelve '' cuando el peer cerró la conexión (EOF)
                return None
            buffer += chunk
            if '\n' in buffer:
                # Encontramos el delimitador: tenemos un mensaje completo
                mensaje, _ = buffer.split('\n', 1)
                return mensaje
    except Exception as e:
        print(f"Error recibiendo mensaje: {e}")
        return None
