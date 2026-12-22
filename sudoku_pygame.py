"""
Taller de Programación III - Visualización PyGame del Sudoku (UNAHUR)

Requiere:  pip install pygame
Archivos:  dejar este archivo junto a sudoku_solver.py y ejecutar
               python sudoku_pygame.py [tablero.txt ...]

Controles:
    Botones del panel derecho (algoritmo, velocidad, iniciar/pausar, paso, reiniciar, tablero).
    Atajos:  ESPACIO iniciar/pausar | N un paso | R reiniciar | T cambiar tablero
             1/2/3 DFS/BFS/A* | +/- velocidad
    Arrastrar un archivo .txt sobre la ventana para cargar otro tablero
    (9 líneas de 9 caracteres, 0 o . = vacía).

Paleta tomada del logo de la UNAHUR: verde #609700, celeste #00A0D0, gris #434547.
"""

import sys
import time
import heapq
from collections import deque
from itertools import count

import pygame

import sudoku_solver as ss

# --------------------------------------------------------------------------
# Paleta (logo UNAHUR)
# --------------------------------------------------------------------------
VERDE = (0x60, 0x97, 0x00)
VERDE_CLARO = (0xE4, 0xEF, 0xCF)
CELESTE = (0x00, 0xA0, 0xD0)
CELESTE_CLARO = (0xD9, 0xF0, 0xF8)
GRIS = (0x43, 0x45, 0x47)
GRIS_MEDIO = (0x95, 0x96, 0x97)
GRIS_CLARO = (0xD9, 0xDA, 0xDB)
FONDO = (0xF7, 0xF7, 0xF7)
BLANCO = (0xFF, 0xFF, 0xFF)
NARANJA = (0xE0, 0x7B, 0x2E)  # solo para marcar retrocesos

ANCHO, ALTO = 1160, 720
CELDA = 64
TX, TY = 36, 116  # esquina del tablero
PX, PW = 660, 464  # panel derecho

# --------------------------------------------------------------------------
# Tableros disponibles
# --------------------------------------------------------------------------

def _parse(texto: str):
    filas = [l.strip() for l in texto.strip().splitlines()]
    return tuple(tuple(0 if ch in ".0" else int(ch) for ch in f) for f in filas)


TABLERO_FACIL = _parse("""
530070000
600195000
098000060
800060003
400803001
700020006
060000280
000419005
000080079
""")

TABLERO_MEDIO = _parse("""
000000907
000420180
000705026
100904000
050000040
000507009
920108000
034059000
507000000
""")

# --------------------------------------------------------------------------
# Versiones "paso a paso" (generadores) de los algoritmos de sudoku_solver.py
# Cada `yield` entrega (nodo_actual, nodos_explorados, tamaño_de_la_frontera)
# --------------------------------------------------------------------------

def gen_dfs(ini):
    pila = [ss.Nodo(ini)]
    n = 0
    while pila:
        nodo = pila.pop()
        n += 1
        yield nodo, n, len(pila)
        if ss.es_solucion(nodo.estado):
            return
        for mov, h in reversed(ss.generar_sucesores(nodo.estado)):
            pila.append(ss.Nodo(h, nodo, mov))


def gen_bfs(ini):
    cola = deque([ss.Nodo(ini)])
    n = 0
    while cola:
        nodo = cola.popleft()
        n += 1
        yield nodo, n, len(cola)
        if ss.es_solucion(nodo.estado):
            return
        for mov, h in ss.generar_sucesores(nodo.estado):
            cola.append(ss.Nodo(h, nodo, mov))


def gen_astar(ini):
    cnt = count()
    heap = [(ss.heuristica(ini), 0, next(cnt), ss.Nodo(ini))]
    n = 0
    while heap:
        _, _, _, nodo = heapq.heappop(heap)
        n += 1
        yield nodo, n, len(heap)
        if ss.es_solucion(nodo.estado):
            return
        for mov, h in ss.generar_sucesores(nodo.estado):
            hijo = ss.Nodo(h, nodo, mov)
            sig = ss.elegir_celda(h)
            ram = len(sig[2]) if sig else 0
            if sig is not None and ram == 0:
                continue  # poda: callejón sin salida
            heapq.heappush(heap, (hijo.g + ss.heuristica(h), ram, next(cnt), hijo))


ALGORITMOS = [("DFS", gen_dfs), ("BFS", gen_bfs), ("A*", gen_astar)]
# (etiqueta, pasos por segundo); None = lo más rápido posible
VELOCIDADES = [("0.25x", 5), ("0.5x", 10), ("1x", 20), ("5x", 100), ("25x", 500), ("Máx", None)]
LIMITE_NODOS = 2_000_000  # protección de memoria (sobre todo para BFS)


# --------------------------------------------------------------------------
# Botón simple
# --------------------------------------------------------------------------

class Boton:
    def __init__(self, rect, texto, accion, activo=None, habilitado=None, texto_fn=None):
        self.rect = pygame.Rect(rect)
        self.texto = texto
        self.accion = accion
        self.activo = activo or (lambda: False)
        self.habilitado = habilitado or (lambda: True)
        self.texto_fn = texto_fn

    def dibujar(self, pantalla, fuente, mouse):
        hab = self.habilitado()
        act = self.activo()
        hover = hab and self.rect.collidepoint(mouse)
        if not hab:
            fondo, borde, color = FONDO, GRIS_CLARO, GRIS_MEDIO
        elif act:
            fondo, borde, color = CELESTE, CELESTE, BLANCO
        else:
            fondo = CELESTE_CLARO if hover else BLANCO
            borde, color = (CELESTE if hover else GRIS_CLARO), GRIS
        pygame.draw.rect(pantalla, fondo, self.rect, border_radius=8)
        pygame.draw.rect(pantalla, borde, self.rect, 2, border_radius=8)
        txt = self.texto_fn() if self.texto_fn else self.texto
        s = fuente.render(txt, True, color)
        pantalla.blit(s, s.get_rect(center=self.rect.center))

    def click(self, pos):
        if self.habilitado() and self.rect.collidepoint(pos):
            self.accion()
            return True
        return False


# --------------------------------------------------------------------------
# Aplicación
# --------------------------------------------------------------------------

class App:
    def __init__(self, tableros_extra=()):
        pygame.init()
        pygame.display.set_caption("Sudoku · Algoritmos de búsqueda · UNAHUR")
        self.pantalla = pygame.display.set_mode((ANCHO, ALTO))
        self.reloj = pygame.time.Clock()
        nombres = "dejavusans,arial,helvetica,liberationsans"
        self.f_num = pygame.font.SysFont(nombres, 36, bold=True)
        self.f_tit = pygame.font.SysFont(nombres, 28, bold=True)
        self.f_txt = pygame.font.SysFont(nombres, 17)
        self.f_bold = pygame.font.SysFont(nombres, 17, bold=True)
        self.f_peq = pygame.font.SysFont(nombres, 14)
        self.f_big = pygame.font.SysFont(nombres, 26, bold=True)

        self.tableros = [("Tablero del TP", ss.TABLERO_PDF),
                         ("Fácil", TABLERO_FACIL),
                         ("Medio", TABLERO_MEDIO)]
        for ruta in tableros_extra:
            self.cargar_archivo(ruta)
        self.idx_tablero = 0
        self.idx_algo = 0
        self.idx_vel = 3
        self.mensaje = ""
        self._crear_botones()
        self.reiniciar()

    # ---------------- botones ----------------
    def _crear_botones(self):
        b = []
        w = (PW - 20) // 3
        for i, (nom, _) in enumerate(ALGORITMOS):
            b.append(Boton((PX + i * (w + 10), 136, w, 44), nom,
                           lambda i=i: self.elegir_algo(i), activo=lambda i=i: self.idx_algo == i))
        wv = (PW - 5 * 8) // 6
        for i, (nom, _) in enumerate(VELOCIDADES):
            b.append(Boton((PX + i * (wv + 8), 220, wv, 40), nom,
                           lambda i=i: setattr(self, "idx_vel", i), activo=lambda i=i: self.idx_vel == i))
        w3 = (PW - 20) // 3
        b.append(Boton((PX, 276, w3, 46), "", self.alternar, activo=lambda: self.corriendo,
                       texto_fn=lambda: "Pausar" if self.corriendo else
                       ("Continuar" if self.n > 0 and not self.terminado else "Iniciar"),
                       habilitado=lambda: not self.terminado and not self.reproduciendo))
        b.append(Boton((PX + w3 + 10, 276, w3, 46), "Reiniciar", self.reiniciar))
        b.append(Boton((PX + 2 * (w3 + 10), 276, w3, 46), "Tablero ▸", self.siguiente_tablero,
                       habilitado=lambda: not self.corriendo))
        b.append(Boton((PX, 332, w3, 46), "Paso", self.un_paso,
                       habilitado=lambda: not self.terminado and not self.corriendo and not self.reproduciendo))
        b.append(Boton((PX + w3 + 10, 332, 2 * w3 + 10, 46), "Ver camino de la solución", self.ver_camino,
                       habilitado=lambda: self.resuelto and not self.reproduciendo))
        self.botones = b

    # ---------------- estado ----------------
    @property
    def inicial(self):
        return self.tableros[self.idx_tablero][1]

    def reiniciar(self):
        self.gen = ALGORITMOS[self.idx_algo][1](self.inicial)
        self.vista = self.inicial
        self.fijos = {(r, c) for r in range(9) for c in range(9) if self.inicial[r][c]}
        self.mov = None
        self.mov_color = VERDE
        self.n = 0
        self.frontera = 0
        self.profundidad = 0
        self.prev_g = -1
        self.retro = 0
        self.mejor = 0
        self.t_run = 0.0
        self.acum = 0.0
        self.corriendo = False
        self.terminado = False
        self.resuelto = False
        self.nodo_sol = None
        self.reproduciendo = False
        self.camino = []
        self.pos_camino = 0
        self.mensaje = ""
        if not ss.tablero_inicial_valido(self.inicial):
            self.mensaje = "El tablero tiene números repetidos."
            self.terminado = True

    def elegir_algo(self, i):
        if not self.corriendo:
            self.idx_algo = i
            self.reiniciar()

    def siguiente_tablero(self):
        self.idx_tablero = (self.idx_tablero + 1) % len(self.tableros)
        self.reiniciar()

    def cargar_archivo(self, ruta):
        try:
            t = ss.cargar_tablero(ruta)
            nombre = ruta.replace("\\", "/").split("/")[-1]
            self.tableros.append((nombre, t))
            self.idx_tablero = len(self.tableros) - 1
            if hasattr(self, "botones"):
                self.reiniciar()
        except Exception as e:  # noqa: BLE001
            self.mensaje = f"No se pudo cargar: {e}"

    def alternar(self):
        if not self.terminado:
            self.corriendo = not self.corriendo

    def un_paso(self):
        self.paso()

    def ver_camino(self):
        if self.resuelto:
            self.camino = ss.reconstruir_camino(self.nodo_sol)
            self.vista = self.inicial
            self.pos_camino = 0
            self.reproduciendo = True
            self.corriendo = False
            self.mov = None

    # ---------------- lógica de un paso ----------------
    def paso(self) -> bool:
        if self.terminado:
            return False
        try:
            nodo, n, f = next(self.gen)
        except StopIteration:
            self.terminado = True
            self.corriendo = False
            self.mensaje = "Sin solución."
            return False
        if self.idx_algo != 1 and self.n > 0 and nodo.g <= self.prev_g:  # BFS no retrocede
            self.retro += 1
            self.mov_color = NARANJA
        else:
            self.mov_color = VERDE
        self.prev_g = nodo.g
        self.n, self.frontera, self.profundidad = n, f, nodo.g
        self.vista, self.mov = nodo.estado, nodo.movimiento
        self.mejor = max(self.mejor, 81 - ss.heuristica(nodo.estado))
        if ss.es_solucion(nodo.estado):
            self.terminado = self.resuelto = True
            self.corriendo = False
            self.nodo_sol = nodo
            self.mensaje = f"¡Resuelto! Camino de {nodo.g} movimientos."
            return False
        if n >= LIMITE_NODOS:
            self.terminado = True
            self.corriendo = False
            self.mensaje = "Límite de nodos alcanzado."
            return False
        return True

    def paso_camino(self):
        if self.pos_camino >= len(self.camino):
            self.reproduciendo = False
            return
        r, c, v = self.camino[self.pos_camino]
        self.vista = ss.aplicar_movimiento(self.vista, r, c, v)
        self.mov, self.mov_color = (r, c, v), VERDE
        self.pos_camino += 1

    def actualizar(self, dt):
        vel = VELOCIDADES[self.idx_vel][1]
        if self.corriendo:
            self.t_run += dt
            if vel is None:
                limite = time.perf_counter() + 0.012
                while time.perf_counter() < limite and self.paso():
                    pass
            else:
                self.acum += dt * vel
                k = int(self.acum)
                self.acum -= k
                limite = time.perf_counter() + 0.025
                for _ in range(k):
                    if not self.paso() or time.perf_counter() > limite:
                        break
        elif self.reproduciendo:
            self.acum += dt * (vel if vel else 200)
            k = int(self.acum)
            self.acum -= k
            for _ in range(k):
                self.paso_camino()

    # ---------------- dibujo ----------------
    def texto(self, s, fuente, color, pos, centro=False):
        surf = fuente.render(s, True, color)
        r = surf.get_rect(center=pos) if centro else surf.get_rect(topleft=pos)
        self.pantalla.blit(surf, r)

    def dibujar_encabezado(self):
        pygame.draw.rect(self.pantalla, BLANCO, (0, 0, ANCHO, 84))
        pygame.draw.line(self.pantalla, GRIS_CLARO, (0, 84), (ANCHO, 84), 2)
        # motivo de cuadraditos verde/celeste (inspirado en el logo)
        for (dx, dy, col) in [(0, 0, VERDE), (24, 0, CELESTE), (0, 24, CELESTE), (24, 24, VERDE)]:
            pygame.draw.rect(self.pantalla, col, (36 + dx, 18 + dy, 21, 21), border_radius=3)
        self.texto("Resolución de Sudoku", self.f_tit, GRIS, (100, 14))
        self.texto("Taller de Programación III  ·  Universidad Nacional de Hurlingham",
                   self.f_txt, GRIS_MEDIO, (100, 50))

    def dibujar_tablero(self):
        p = self.pantalla
        total = CELDA * 9
        pygame.draw.rect(p, BLANCO, (TX, TY, total, total))
        # resaltar fila/columna de la celda actual
        if self.mov:
            r0, c0, _ = self.mov
            pygame.draw.rect(p, CELESTE_CLARO, (TX, TY + r0 * CELDA, total, CELDA))
            pygame.draw.rect(p, CELESTE_CLARO, (TX + c0 * CELDA, TY, CELDA, total))
            col = VERDE_CLARO if self.mov_color == VERDE else (0xF8, 0xE1, 0xCC)
            pygame.draw.rect(p, col, (TX + c0 * CELDA, TY + r0 * CELDA, CELDA, CELDA))
        # celdas fijas con fondo gris suave
        for (r, c) in self.fijos:
            pygame.draw.rect(p, (0xEE, 0xEF, 0xEF), (TX + c * CELDA + 1, TY + r * CELDA + 1, CELDA - 1, CELDA - 1))
        # líneas
        for i in range(10):
            grosor = 4 if i % 3 == 0 else 1
            color = GRIS if i % 3 == 0 else GRIS_MEDIO
            pygame.draw.line(p, color, (TX, TY + i * CELDA), (TX + total, TY + i * CELDA), grosor)
            pygame.draw.line(p, color, (TX + i * CELDA, TY), (TX + i * CELDA, TY + total), grosor)
        # números
        for r in range(9):
            for c in range(9):
                v = self.vista[r][c]
                if v:
                    if (r, c) in self.fijos:
                        color = GRIS
                    elif self.mov and (r, c) == self.mov[:2]:
                        color = self.mov_color
                    else:
                        color = CELESTE
                    self.texto(str(v), self.f_num, color,
                               (TX + c * CELDA + CELDA // 2, TY + r * CELDA + CELDA // 2 + 1), centro=True)

    def tarjeta(self, x, y, w, h, titulo, valor, color=GRIS):
        pygame.draw.rect(self.pantalla, BLANCO, (x, y, w, h), border_radius=10)
        pygame.draw.rect(self.pantalla, GRIS_CLARO, (x, y, w, h), 2, border_radius=10)
        pygame.draw.rect(self.pantalla, color, (x, y + 12, 5, h - 24), border_radius=2)
        self.texto(titulo, self.f_peq, GRIS_MEDIO, (x + 18, y + 10))
        self.texto(valor, self.f_big, color, (x + 18, y + 32))

    def dibujar_panel(self):
        self.texto("ALGORITMO", self.f_peq, GRIS_MEDIO, (PX, 112))
        self.texto("VELOCIDAD", self.f_peq, GRIS_MEDIO, (PX, 196))
        mouse = pygame.mouse.get_pos()
        for b in self.botones:
            b.dibujar(self.pantalla, self.f_bold, mouse)

        llenas = 81 - ss.heuristica(self.vista)
        w = (PW - 12) // 2
        datos = [
            ("Nodos explorados", f"{self.n:,}".replace(",", "."), CELESTE),
            ("Celdas llenas", f"{llenas} / 81", VERDE),
            ("Profundidad", f"{self.profundidad}", GRIS),
            ("Frontera (abiertos)", f"{self.frontera:,}".replace(",", "."), GRIS),
            ("Retrocesos", f"{self.retro:,}".replace(",", "."), NARANJA),
            ("Tiempo de búsqueda", f"{self.t_run:.2f} s", GRIS),
        ]
        for i, (t, v, col) in enumerate(datos):
            self.tarjeta(PX + (i % 2) * (w + 12), 398 + (i // 2) * 84, w, 74, t, v, col)

        # barra de progreso
        faltan = 81 - len(self.fijos)
        hechas = max(0, llenas - len(self.fijos))
        frac = hechas / faltan if faltan else 1
        self.texto("PROGRESO DE LA RESOLUCIÓN", self.f_peq, GRIS_MEDIO, (PX, 654))
        self.texto(f"{int(frac * 100)} %", self.f_peq, GRIS, (PX + PW - 34, 654))
        pygame.draw.rect(self.pantalla, GRIS_CLARO, (PX, 674, PW, 16), border_radius=8)
        if frac > 0:
            pygame.draw.rect(self.pantalla, VERDE, (PX, 674, max(16, int(PW * frac)), 16), border_radius=8)
        mejor_x = PX + int(PW * max(0, self.mejor - len(self.fijos)) / faltan) if faltan else PX
        pygame.draw.line(self.pantalla, CELESTE, (mejor_x, 670), (mejor_x, 694), 3)

    def dibujar_pie(self):
        nombre = self.tableros[self.idx_tablero][0]
        self.texto(f"Tablero: {nombre}   ·   {ALGORITMOS[self.idx_algo][0]}", self.f_txt, GRIS, (TX, 92))
        if self.mensaje:
            col = VERDE if self.resuelto else NARANJA
            self.texto(self.mensaje, self.f_bold, col, (TX + 330, 92))

    def dibujar(self):
        self.pantalla.fill(FONDO)
        self.dibujar_encabezado()
        self.dibujar_tablero()
        self.dibujar_panel()
        self.dibujar_pie()
        pygame.display.flip()

    # ---------------- bucle ----------------
    def eventos(self):
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return False
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                for b in self.botones:
                    if b.click(e.pos):
                        break
            elif e.type == pygame.DROPFILE:
                self.cargar_archivo(e.file)
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_SPACE:
                    self.alternar()
                elif e.key == pygame.K_n:
                    if not self.corriendo and not self.reproduciendo:
                        self.paso()
                elif e.key == pygame.K_r:
                    self.reiniciar()
                elif e.key == pygame.K_t and not self.corriendo:
                    self.siguiente_tablero()
                elif e.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    self.elegir_algo(e.key - pygame.K_1)
                elif e.key in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS):
                    self.idx_vel = min(len(VELOCIDADES) - 1, self.idx_vel + 1)
                elif e.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    self.idx_vel = max(0, self.idx_vel - 1)
        return True

    def correr(self):
        activo = True
        while activo:
            dt = self.reloj.tick(60) / 1000
            activo = self.eventos()
            self.actualizar(dt)
            self.dibujar()
        pygame.quit()


def main():
    App(tableros_extra=sys.argv[1:]).correr()


if __name__ == "__main__":
    main()
