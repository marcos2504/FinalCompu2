
import time
import logging
import socket


def configurar_logging(nombre, nivel=logging.INFO):
    """
    Configura el logging para un módulo.
    
    Args:
        nombre (str): Nombre del logger
        nivel: Nivel de logging (INFO, DEBUG, etc.)
    
    Returns:
        Logger configurado
    """
    logger = logging.getLogger(nombre)
    logger.setLevel(nivel)
    
    # Crear handler para consola si no existe
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setLevel(nivel)
        
        # Formato de los mensajes
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    
    return logger


def timestamp():
    """
    Retorna un timestamp formateado.
    
    Returns:
        str: Timestamp en formato legible
    """
    return time.strftime('%Y-%m-%d %H:%M:%S')


def simular_trabajo(segundos, descripcion=""):
    """
    Simula trabajo/procesamiento con un sleep.
    
    Args:
        segundos (int): Segundos a esperar
        descripcion (str): Descripción del trabajo
    """
    if descripcion:
        print(f"[{timestamp()}] {descripcion}...")
    time.sleep(segundos)


def crear_socket_servidor(host, port, familia_preferida=None):
    """
    Crea un socket servidor con soporte dual-stack (IPv4 e IPv6).

    Estrategia dual-stack
    ---------------------
    Se intenta crear un socket IPv6 con IPV6_V6ONLY=0, lo que permite
    que el SO acepte conexiones IPv4 mapeadas a IPv6 (::ffff:x.x.x.x).
    Así un solo socket atiende ambos protocolos. Si IPv6 no está
    disponible en el SO, se cae automáticamente a IPv4.

    Opciones de socket usadas:
      SO_REUSEADDR: permite reutilizar el puerto inmediatamente después
                    de reiniciar el servidor (evita "Address already in use")
      IPV6_V6ONLY=0: habilita el mapeo IPv4-in-IPv6 para dual-stack

    Args:
        host (str): Host para escuchar ('0.0.0.0' para IPv4, '::' para IPv6)
        port (int): Puerto para escuchar
        familia_preferida: socket.AF_INET o socket.AF_INET6, None para auto

    Returns:
        tuple: (socket, familia_usada, host_real, port_real)
    """
    sock = None
    familia_usada = None
    logger = logging.getLogger(__name__)
    
    # Convertir host especial para dual-stack
    if host == '0.0.0.0':
        host_ipv6 = '::'
    else:
        host_ipv6 = host
    
    # Intentar IPv6 dual-stack primero (soporta IPv4 e IPv6)
    if familia_preferida is None or familia_preferida == socket.AF_INET6:
        try:
            sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            
            # Configurar dual-stack: permitir conexiones IPv4 e IPv6
            # IPV6_V6ONLY = 0 permite conexiones IPv4 mapeadas a IPv6
            try:
                sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
                logger.info(f"Socket IPv6 dual-stack creado en [{host_ipv6}]:{port}")
            except (AttributeError, OSError):
                # Algunos sistemas no soportan IPV6_V6ONLY
                logger.info(f"Socket IPv6 creado en [{host_ipv6}]:{port} (IPV6_V6ONLY no disponible)")
            
            sock.bind((host_ipv6, port))
            familia_usada = socket.AF_INET6
            return (sock, familia_usada, host_ipv6, port)
        except (OSError, socket.error) as e:
            # IPv6 no disponible o error
            logger.warning(f"No se pudo crear socket IPv6: {e}. Intentando IPv4...")
            if sock:
                sock.close()
            sock = None
    
    # Si IPv6 falló o se prefiere IPv4, usar IPv4
    if sock is None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        host_ipv4 = host if host != '::' else '0.0.0.0'
        sock.bind((host_ipv4, port))
        familia_usada = socket.AF_INET
        logger.info(f"Socket IPv4 creado en {host_ipv4}:{port}")
        return (sock, familia_usada, host_ipv4, port)

def conectar_socket_cliente(host, port):
    """
    Crea un socket cliente y se conecta al servidor.

    Usa socket.getaddrinfo() para resolver el host tanto en IPv4 como IPv6
    (AF_UNSPEC), y prueba cada dirección disponible en orden hasta
    conectarse exitosamente.

    getaddrinfo() es la función estándar POSIX para resolución de nombres;
    devuelve una lista de tuplas (familia, tipo, proto, canonname, sockaddr)
    que cubren todas las familias soportadas por el SO para ese host.

    Esto hace que el cliente sea agnóstico al protocolo: funciona igual
    si el servidor escucha en IPv4, IPv6 o dual-stack.

    Args:
        host (str): Host del servidor (nombre o IP)
        port (int): Puerto del servidor

    Returns:
        socket: Socket conectado

    Raises:
        ConnectionError: Si no se puede conectar a ninguna dirección
    """
    # getaddrinfo resuelve el host y devuelve todas las familias disponibles
    try:
        addrinfo = socket.getaddrinfo(host, port, socket.AF_UNSPEC, socket.SOCK_STREAM)
    except socket.gaierror as e:
        raise ConnectionError(f"No se pudo resolver {host}:{port} - {e}")

    # Intentar conectar con cada dirección disponible
    ultimo_error = None
    for familia, tipo, proto, canonname, sockaddr in addrinfo:
        try:
            sock = socket.socket(familia, tipo, proto)
            sock.connect(sockaddr)
            return sock
        except OSError as e:
            ultimo_error = e
            if sock:
                sock.close()
            continue
    
    # Si llegamos aquí, ninguna conexión funcionó
    raise ConnectionError(f"No se pudo conectar a {host}:{port} - {ultimo_error}")