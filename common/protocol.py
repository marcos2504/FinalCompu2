"""
Protocolo de comunicación para el sistema de Food Court.
Define el formato de mensajes entre cliente-mall-restaurante.
"""

import json


# Constantes del protocolo
BUFFER_SIZE = 4096
ENCODING = 'utf-8'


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
    
    Args:
        socket: Socket TCP conectado
        mensaje (str): Mensaje a enviar
    """
    try:
        # Agregar delimitador de fin de mensaje
        data = (mensaje + '\n').encode(ENCODING)
        socket.sendall(data)
    except Exception as e:
        print(f"Error enviando mensaje: {e}")
        raise


def recibir_mensaje(socket):
    """
    Recibe un mensaje por socket TCP.
    Lee hasta encontrar el delimitador '\n'.
    
    Args:
        socket: Socket TCP conectado
    
    Returns:
        str: Mensaje recibido (sin el delimitador)
    """
    try:
        buffer = ""
        while True:
            chunk = socket.recv(BUFFER_SIZE).decode(ENCODING)
            if not chunk:
                # Conexión cerrada
                return None
            buffer += chunk
            if '\n' in buffer:
                # Encontramos el delimitador
                mensaje, _ = buffer.split('\n', 1)
                return mensaje
    except Exception as e:
        print(f"Error recibiendo mensaje: {e}")
        return None
