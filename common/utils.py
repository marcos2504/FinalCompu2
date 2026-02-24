
import time
import logging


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

