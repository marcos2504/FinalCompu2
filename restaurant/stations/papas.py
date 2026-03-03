
import time
from restaurant.stations.base import EstacionBase


class EstacionPapas(EstacionBase):
    """Estación que procesa papas fritas."""
    
    def __init__(self, queue_entrada, queue_salida):
        """Inicializa la estación de papas."""
        super().__init__("PAPAS", queue_entrada, queue_salida)
        
        # Tiempos de preparación (en segundos)
        self.tiempos = {
            'papas': 2,
            'papas_fritas': 2,
            'aros_cebolla': 3,
            'ensalada': 2,
            'default': 2
        }
    
    def procesar_item(self, item):
        """
        Procesa papas o acompañamientos.
        
        Args:
            item (str): Item a preparar
        
        Returns:
            int: Tiempo de preparación
        """
        item_lower = item.lower()
        tiempo = self.tiempos.get(item_lower, self.tiempos['default'])
        
        # Simular preparación
        time.sleep(tiempo)
        
        return tiempo


def worker_papas(queue_entrada, queue_salida):
    """
    Función worker para ejecutar en un proceso separado.
    
    Args:
        queue_entrada (Queue): Cola de tareas entrantes
        queue_salida (Queue): Cola de resultados
    """
    estacion = EstacionPapas(queue_entrada, queue_salida)
    estacion.ejecutar()
