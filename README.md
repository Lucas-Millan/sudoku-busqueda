# Sudoku con algoritmos de búsqueda

Resuelve un Sudoku como un problema de búsqueda en un espacio de estados y compara DFS, BFS y A*. Incluye una visualización en PyGame que muestra cada algoritmo paso a paso.

Trabajo para Taller de Programación III (UNAHUR, 2026).

## Comparación

Mismo tablero, 62 celdas vacías:

| Algoritmo | Nodos explorados | Tiempo |
|---|---|---|
| A* | 8.324 | 1,43 s |
| DFS | 17.312 | 0,99 s |
| BFS | 134.463 | 10,07 s |

A* explora la mitad de los nodos que DFS, pero tarda un poco más: mantener la cola de prioridad y calcular la heurística tiene su costo. Los tiempos dependen de la computadora; los nodos, no.

## Uso

```bash
python sudoku_solver.py                  # los tres algoritmos
python sudoku_solver.py tablero.txt dfs  # un tablero propio con un algoritmo

pip install pygame
python sudoku_pygame.py                  # visualización
```

El tablero es un archivo de 9 líneas con 9 caracteres; las celdas vacías van con `0` o `.`.
