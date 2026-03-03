# Sistema Distribuido de Pedidos — Food Court

**Proyecto Final — Computación II**

Sistema distribuido de gestión de pedidos para un patio de comidas (Food Court),
implementado exclusivamente con la **biblioteca estándar de Python** (sin frameworks
externos), integrando los principales mecanismos de concurrencia y comunicación
vistos en la materia.

## 2. Arquitectura general

```
┌─────────────────────────┐
│      CLIENTE (CLI)      │  argparse + socket TCP
│    client/client.py     │
└───────────┬─────────────┘
            │  TCP :5000  (JSON + delimitador \n)
            ▼
┌─────────────────────────┐
│      MALL SERVER        │  socket TCP + threading (1 thread/cliente)
│    mall/server.py       │  Rol: ROUTER / PROXY
└───────────┬─────────────┘
            │  TCP :5001 / :5002 / :5003
            ▼
┌───────────────────────────────────────────────────────────┐
│              RESTAURANTE SERVER                           │
│           restaurant/server.py                            │
│                                                           │
│   asyncio event loop  ←→  run_in_executor (threads)       │
│                                                           │
│   ── MULTIPROCESSING (paralelismo real, sin GIL) ──       │
│                                                           │
│   multiprocessing.Queue  ──►  Process: Estación Cocina    │
│   multiprocessing.Queue  ──►  Process: Estación Papas     │
│   multiprocessing.Queue  ──►  Process: Estación Bebidas   │
│                                                           │
│   queue_resultados  ◄── Todas las estaciones              │
└───────────────────────────────────────────────────────────┘
```

### Roles de cada componente

- **Cliente**: Punto de entrada. El usuario elige restaurante, mesa e items.
- **Mall**: Intermediario (proxy). Recibe el pedido y lo enruta al restaurante correcto.
- **Restaurante**: Coordinador (dispatcher). Divide el pedido en subtareas y las distribuye.
- **Estaciones**: Workers. Procesan items específicos en paralelo (cocina, papas, bebidas).

---

## 3. Cómo ejecutar el sistema

### Opción A: Local (sin Docker)

```bash
# Terminal 1: Mall
cd final/mall
python3 server.py --port 5000

# Terminal 2: Burger King
cd final/restaurant
python3 server.py --nombre BURGER_KING --port 5001

# Terminal 3: McDonald's
cd final/restaurant
python3 server.py --nombre MCDONALDS --port 5002

# Terminal 4: KFC
cd final/restaurant
python3 server.py --nombre KFC --port 5003

# Terminal 5: Cliente
cd final/client
python3 client.py -r BURGER_KING -m 1 -i hamburguesa papas bebida
```

### Opción B: Con Docker

```bash
cd final

# Construir e iniciar
docker compose build
docker compose up -d

# Ver logs
docker compose logs -f

# Hacer pedidos (desde tu máquina)
cd client
python3 client.py -r BURGER_KING -m 1 -i hamburguesa papas bebida

# Detener
docker compose down
```


