"""
Taller de Programación III - Resolución de Sudoku mediante algoritmos de búsqueda

Algoritmos implementados:
    - DFS (Depth-First Search)      -> pila (LIFO)
    - BFS (Breadth-First Search)    -> cola (FIFO)
    - A* (extra)                    -> cola de prioridad con f(n) = g(n) + h(n)

Representación del tablero:
    Tupla de 9 tuplas de 9 enteros (inmutable, por lo tanto hashable y segura
    para compartir entre estados). 0 = celda vacía, 1..9 = número.

Uso:
    python sudoku_solver.py                  # resuelve el tablero del PDF con los 3 algoritmos
    python sudoku_solver.py tablero.txt      # carga un tablero desde archivo
    python sudoku_solver.py tablero.txt dfs  # solo un algoritmo (dfs | bfs | astar)

Formato del archivo: 9 líneas de 9 caracteres; usar 0 o . para celdas vacías.
"""

import sys
import time
import heapq
from collections import deque
from itertools import count

# ----------------------------------------------------------------------------
# 1. REPRESENTACIÓN DEL TABLERO
# ----------------------------------------------------------------------------

Board = tuple  # tuple[tuple[int, ...], ...]

# Tablero de la Fig. 1 del enunciado (0 = vacía)
TABLERO_PDF = (
    (0, 0, 0, 9, 0, 2, 0, 0, 0),
    (0, 4, 0, 0, 0, 0, 0, 5, 0),
    (0, 0, 2, 0, 0, 0, 3, 0, 0),
    (2, 0, 0, 0, 0, 0, 0, 0, 7),
    (0, 0, 0, 4, 5, 6, 0, 0, 0),
    (6, 0, 0, 0, 0, 0, 0, 0, 9),
    (0, 0, 7, 0, 0, 0, 8, 0, 0),
    (0, 3, 0, 0, 0, 0, 0, 4, 0),
    (0, 0, 0, 2, 0, 7, 0, 0, 0),
)


def cargar_tablero(ruta: str) -> Board:
    """Carga un tablero desde un archivo de texto (9 líneas de 9 caracteres)."""
    filas = []
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip().replace(" ", "")
            if not linea:
                continue
            filas.append(tuple(0 if ch in ".0_" else int(ch) for ch in linea))
    if len(filas) != 9 or any(len(f) != 9 for f in filas):
        raise ValueError("El tablero debe tener 9 filas de 9 columnas.")
    return tuple(filas)


def imprimir_tablero(tablero: Board) -> None:
    """Imprime el tablero con separadores de sub-cuadrículas."""
    for r, fila in enumerate(tablero):
        if r % 3 == 0 and r != 0:
            print("------+-------+------")
        partes = []
        for c, v in enumerate(fila):
            if c % 3 == 0 and c != 0:
                partes.append("|")
            partes.append(str(v) if v else ".")
        print(" ".join(partes))


# ----------------------------------------------------------------------------
# 2. VALIDACIÓN DE MOVIMIENTOS
# ----------------------------------------------------------------------------

def es_movimiento_valido(tablero: Board, fila: int, col: int, valor: int) -> bool:
    """
    Un movimiento (asignar `valor` a la celda vacía (fila, col)) es válido si:
      - la celda está vacía,
      - el valor no aparece en la fila,
      - el valor no aparece en la columna,
      - el valor no aparece en la sub-cuadrícula de 3x3.
    """
    if tablero[fila][col] != 0:
        return False
    if valor in tablero[fila]:
        return False
    if any(tablero[r][col] == valor for r in range(9)):
        return False
    f0, c0 = 3 * (fila // 3), 3 * (col // 3)
    for r in range(f0, f0 + 3):
        for c in range(c0, c0 + 3):
            if tablero[r][c] == valor:
                return False
    return True


def candidatos(tablero: Board, fila: int, col: int) -> list:
    """Valores que se pueden colocar en la celda (fila, col)."""
    return [v for v in range(1, 10) if es_movimiento_valido(tablero, fila, col, v)]


def tablero_inicial_valido(tablero: Board) -> bool:
    """Verifica que los números fijos iniciales no se contradigan entre sí."""
    for r in range(9):
        for c in range(9):
            v = tablero[r][c]
            if v == 0:
                continue
            # Se vacía temporalmente la celda para chequear contra las demás
            fila = tablero[r][:c] + (0,) + tablero[r][c + 1:]
            temp = tablero[:r] + (fila,) + tablero[r + 1:]
            if not es_movimiento_valido(temp, r, c, v):
                return False
    return True


def es_solucion(tablero: Board) -> bool:
    """Estado final: sin celdas vacías (y las restricciones se cumplen por construcción)."""
    return all(v != 0 for fila in tablero for v in fila)


# ----------------------------------------------------------------------------
# 3. GENERACIÓN DE SUCESORES
# ----------------------------------------------------------------------------

def elegir_celda(tablero: Board):
    """
    Heurística de selección de celda (MRV: Minimum Remaining Values):
    elige la celda vacía con MENOS candidatos. Devuelve (fila, col, lista_candidatos)
    o None si no hay celdas vacías. Si alguna celda vacía no tiene candidatos,
    devuelve esa celda con lista vacía (callejón sin salida, se poda enseguida).
    """
    mejor = None
    for r in range(9):
        for c in range(9):
            if tablero[r][c] == 0:
                cands = candidatos(tablero, r, c)
                if mejor is None or len(cands) < len(mejor[2]):
                    mejor = (r, c, cands)
                    if len(cands) <= 1:
                        return mejor
    return mejor


def aplicar_movimiento(tablero: Board, fila: int, col: int, valor: int) -> Board:
    """Devuelve un NUEVO tablero con el valor asignado (el original no se modifica)."""
    nueva_fila = tablero[fila][:col] + (valor,) + tablero[fila][col + 1:]
    return tablero[:fila] + (nueva_fila,) + tablero[fila + 1:]


def generar_sucesores(tablero: Board) -> list:
    """
    Genera los estados sucesores. Para evitar generar el mismo estado por distintos
    órdenes de asignación (que haría explotar el espacio de búsqueda), se elige UNA
    celda vacía (la de menos candidatos) y se genera un sucesor por cada valor válido.
    Devuelve una lista de tuplas (movimiento, nuevo_tablero) con movimiento=(fila, col, valor).
    """
    elegida = elegir_celda(tablero)
    if elegida is None:
        return []
    fila, col, cands = elegida
    return [((fila, col, v), aplicar_movimiento(tablero, fila, col, v)) for v in cands]


# ----------------------------------------------------------------------------
# 4. NODOS Y RECONSTRUCCIÓN DEL CAMINO
# ----------------------------------------------------------------------------

class Nodo:
    """Nodo del árbol de búsqueda: estado + puntero al padre + movimiento que lo generó."""
    __slots__ = ("estado", "padre", "movimiento", "g")

    def __init__(self, estado, padre=None, movimiento=None):
        self.estado = estado
        self.padre = padre
        self.movimiento = movimiento
        self.g = 0 if padre is None else padre.g + 1


def reconstruir_camino(nodo: Nodo) -> list:
    """Sigue los punteros al padre y devuelve la lista de movimientos (fila, col, valor)."""
    movs = []
    while nodo.padre is not None:
        movs.append(nodo.movimiento)
        nodo = nodo.padre
    movs.reverse()
    return movs


# ----------------------------------------------------------------------------
# 5. ALGORITMOS DE BÚSQUEDA
# ----------------------------------------------------------------------------

def dfs(inicial: Board, limite_nodos: int = None):
    """
    DFS con pila (LIFO). Explora una rama hasta el fondo y, si llega a un
    callejón sin salida, retrocede (backtracking implícito: se desapila).
    Devuelve (nodo_solucion | None, nodos_explorados).
    """
    pila = [Nodo(inicial)]
    explorados = 0
    while pila:
        nodo = pila.pop()
        explorados += 1
        if es_solucion(nodo.estado):
            return nodo, explorados
        if limite_nodos and explorados >= limite_nodos:
            return None, explorados
        # reversed: para que el primer sucesor (valor más chico) se explore primero
        for mov, hijo in reversed(generar_sucesores(nodo.estado)):
            pila.append(Nodo(hijo, nodo, mov))
    return None, explorados


def bfs(inicial: Board, limite_nodos: int = None):
    """
    BFS con cola (FIFO). Explora nivel por nivel (todas las asignaciones de la
    primera celda, luego de la segunda, etc.). Garantiza encontrar la solución
    con menos pasos, aunque en Sudoku todas tienen la misma profundidad
    (= cantidad de celdas vacías), por lo que gasta mucha más memoria que DFS.
    """
    cola = deque([Nodo(inicial)])
    explorados = 0
    while cola:
        nodo = cola.popleft()
        explorados += 1
        if es_solucion(nodo.estado):
            return nodo, explorados
        if limite_nodos and explorados >= limite_nodos:
            return None, explorados
        for mov, hijo in generar_sucesores(nodo.estado):
            cola.append(Nodo(hijo, nodo, mov))
    return None, explorados


def heuristica(tablero: Board) -> int:
    """
    h(n) = cantidad de celdas vacías. Es admisible: cada movimiento llena
    exactamente una celda, así que faltan EXACTAMENTE h(n) movimientos.
    """
    return sum(1 for fila in tablero for v in fila if v == 0)


def a_estrella(inicial: Board, limite_nodos: int = None):
    """
    A* con f(n) = g(n) + h(n), con h = celdas vacías.
    Como g + h es constante en Sudoku (cada paso suma 1 a g y resta 1 a h),
    el desempate decide el orden: se prefiere el estado cuya próxima celda
    tenga MENOS candidatos (el más restringido), lo que acerca la búsqueda a un
    comportamiento "primero el mejor" muy eficiente. Los estados con una celda
    vacía sin candidatos se descartan (poda).
    """
    contador = count()  # desempate final estable
    h0 = heuristica(inicial)
    heap = [(h0, 0, next(contador), Nodo(inicial))]
    explorados = 0
    while heap:
        _, _, _, nodo = heapq.heappop(heap)
        explorados += 1
        if es_solucion(nodo.estado):
            return nodo, explorados
        if limite_nodos and explorados >= limite_nodos:
            return None, explorados
        for mov, hijo in generar_sucesores(nodo.estado):
            hijo_nodo = Nodo(hijo, nodo, mov)
            f = hijo_nodo.g + heuristica(hijo)
            siguiente = elegir_celda(hijo)
            ramificacion = len(siguiente[2]) if siguiente else 0
            if siguiente is not None and ramificacion == 0:
                continue  # poda: callejón sin salida
            heapq.heappush(heap, (f, ramificacion, next(contador), hijo_nodo))
    return None, explorados


# ----------------------------------------------------------------------------
# 6. EJECUCIÓN Y MEDICIÓN
# ----------------------------------------------------------------------------

ALGORITMOS = {"dfs": ("DFS", dfs), "bfs": ("BFS", bfs), "astar": ("A*", a_estrella)}


def resolver(tablero: Board, clave: str, limite_nodos: int = None, mostrar=True):
    nombre, funcion = ALGORITMOS[clave]
    t0 = time.perf_counter()
    nodo, explorados = funcion(tablero, limite_nodos)
    dt = time.perf_counter() - t0
    if mostrar:
        print(f"\n=== {nombre} ===")
        if nodo is None:
            print(f"Sin solución (o límite alcanzado). Nodos explorados: {explorados}")
        else:
            camino = reconstruir_camino(nodo)
            print(f"Solución encontrada en {dt:.4f} s")
            print(f"Nodos explorados: {explorados} | Movimientos en el camino: {len(camino)}")
            print("Primeros movimientos (fila, col, valor):", camino[:5], "...")
            print("Tablero resuelto:")
            imprimir_tablero(nodo.estado)
    return nodo, explorados, dt


def main():
    args = sys.argv[1:]
    tablero = cargar_tablero(args[0]) if args else TABLERO_PDF
    algoritmos = [args[1].lower()] if len(args) > 1 else ["dfs", "bfs", "astar"]

    print("Tablero inicial:")
    imprimir_tablero(tablero)

    if not tablero_inicial_valido(tablero):
        print("\nEl tablero inicial es inválido (hay números repetidos).")
        return

    resumen = []
    for clave in algoritmos:
        # BFS puede consumir muchísima memoria: se limita para no colgar la máquina
        limite = 2_000_000 if clave == "bfs" else None
        nodo, explorados, dt = resolver(tablero, clave, limite)
        resumen.append((ALGORITMOS[clave][0], nodo is not None, explorados, dt))

    print("\n=== Comparación ===")
    print(f"{'Algoritmo':<10}{'Resuelto':<10}{'Nodos explorados':<20}{'Tiempo (s)':<10}")
    for nombre, ok, n, dt in resumen:
        print(f"{nombre:<10}{'Sí' if ok else 'No':<10}{n:<20}{dt:<10.4f}")


if __name__ == "__main__":
    main()
