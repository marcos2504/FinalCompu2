import time
from restaurant.stations.base import EstacionBase


class EstacionCocina(EstacionBase):
    """Estación que procesa items de cocina."""
    
    def __init__(self, queue_entrada, queue_salida):
        """Inicializa la estación de cocina."""
        super().__init__("COCINA", queue_entrada, queue_salida)
        
        # Tiempos de preparación para diferentes items (en segundos)
        self.tiempos = {
            'hamburguesa': 3,
            'big_mac': 4,
            'whopper': 4,
            'pollo': 5,
            'nuggets': 2,
            'default': 3
        }
    
    def procesar_item(self, item):
        """
        Procesa un item de cocina.
        
        Args:
            item (str): Item a cocinar
        
        Returns:
            int: Tiempo de cocción
        """
        # Buscar tiempo específico o usar default
        item_lower = item.lower()
        tiempo = self.tiempos.get(item_lower, self.tiempos['default'])
        
        # Simular cocción
        time.sleep(tiempo)
        
        return tiempo


def worker_cocina(queue_entrada, queue_salida):
    """
    Función worker para ejecutar en un proceso separado.
    
    Args:
        queue_entrada (Queue): Cola de tareas entrantes
        queue_salida (Queue): Cola de resultados
    """
    estacion = EstacionCocina(queue_entrada, queue_salida)
    estacion.ejecutar()
