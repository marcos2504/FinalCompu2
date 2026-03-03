import time
from restaurant.stations.base import EstacionBase


class EstacionBebidas(EstacionBase):
    """Estación que procesa bebidas."""
    
    def __init__(self, queue_entrada, queue_salida):
        """Inicializa la estación de bebidas."""
        super().__init__("BEBIDAS", queue_entrada, queue_salida)
        
        # Tiempos de preparación (en segundos)
        self.tiempos = {
            'bebida': 1,
            'coca': 1,
            'sprite': 1,
            'fanta': 1,
            'agua': 1,
            'jugo': 2,
            'licuado': 3,
            'cafe': 2,
            'helado': 2,
            'default': 1
        }
    
    def procesar_item(self, item):
        """
        Procesa una bebida.
        
        Args:
            item (str): Bebida a preparar
        
        Returns:
            int: Tiempo de preparación
        """
        item_lower = item.lower()
        tiempo = self.tiempos.get(item_lower, self.tiempos['default'])
        
        # Simular preparación
        time.sleep(tiempo)
        
        return tiempo


def worker_bebidas(queue_entrada, queue_salida):
    """
    Función worker para ejecutar en un proceso separado.
    
    Args:
        queue_entrada (Queue): Cola de tareas entrantes
        queue_salida (Queue): Cola de resultados
    """
    estacion = EstacionBebidas(queue_entrada, queue_salida)
    estacion.ejecutar()