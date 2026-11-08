import pymunk
from dataclasses import dataclass
from typing import List, Mapping
from ..cerebro.contexto_ejecucion import Intencion
from ..cerebro.comportamiento.primitivas import PASOS, puede_patear
from Src.partido.modelos.cancha import (
    ANCHO_CANCHA,
    ANCHO_PAREDES,
    LARGO_ARCOS,
    LARGO_CANCHA,
    Posicion,
)
from Src.partido.modelos.estado_partido import EstadoPartido
import math

MASA_JUGADOR = 3
MASA_POR_PUNTO_STRENGTH = 0.01
MASA_PELOTA = 1

RADIO_PELOTA = 0.8
RADIO_JUGADOR = 1.2
RADIO_PARED = ANCHO_PAREDES / 2
RESTITUCION_PARED = 2.5
TIPO_COLISION_PARED = 1
TIPO_COLISION_PELOTA = 2
TIPO_COLISION_JUGADOR = 3
CATEGORIA_PELOTA = 1
CATEGORIA_PARED = 1 << 2
CATEGORIA_JUGADOR = 1 << 1

VELOCIDAD_MAXIMA_PELOTA = 60.0
VELOCIDAD_MINIMA_PELOTA = 0.1

@dataclass(frozen=True)
class Gol:
    id_club: int

class MotorDeJuego:
    def __init__(self, estado : EstadoPartido):
        # ------ 1. CREAR ESPACIO FISICO --------
        self.espacio = pymunk.Space()
        # ponerle gravedad cero porque el partido es horizontal   
        self.espacio.gravity = (0,0)
        # agregarle friccion del aire
        self.espacio.damping = 0.95 ** (1 / 4)
        self.espacio.iterations = 30

        # ------ 2. CREAR PAREDES DE CANCHA --------
        self._crear_paredes()
        self.espacio.on_collision(
            TIPO_COLISION_PARED,
            TIPO_COLISION_PELOTA,
            pre_solve=self._rebote_intenso_en_pared,
        )

        # ------ 3. CREAR JUGADORES Y PELOTA --------
        # Crear cuerpo de pelota
        self.cuerpo_pelota = self._crear_cuerpo_pelota(estado.posicion_pelota)

        # Crear los cuerpos de los jugadores mapeados por su ID
        self.cuerpos_jugadores = {}
        for equipo in estado.equipos:
            for jugador in equipo.jugadores:
                cuerpo = self._crear_cuerpo_jugador(
                    jugador.posicion_tick,
                    jugador.pacss.strength,
                )
                self.cuerpos_jugadores[jugador.id_jugador] = cuerpo
                forma = next(
                    forma
                    for forma in cuerpo.shapes
                    if isinstance(forma, pymunk.Circle)
                )
                if not jugador.es_titular:
                    forma.filter = pymunk.ShapeFilter(mask=0)

    def resolver(self, estado, intenciones: Mapping[int, Intencion]) -> List[Gol]:
        # obtener body de pelota
        pelota = self.cuerpo_pelota
        
        # 1. Mover o patear según intenciones de cada jugador
        for id_jugador, intencion in intenciones.items():
            # obtener jugador en partido
            jugador = estado.jugador(id_jugador)
            # obtener body de jugador
            cuerpo = self.cuerpos_jugadores[id_jugador]
            
            if intencion.tipo == "mover" and intencion.detalle in PASOS:
                # obtener la direccion hacia donde moverse
                dx, dy = PASOS[intencion.detalle]
                # obtener la velocidad a la cual moverse
                vel = jugador.pacss.speed * (intencion.porcentaje / 100.0)
                # mover el body a esa velocidad en esa direccion
                cuerpo.velocity = (dx * vel, dy * vel)
                
            elif intencion.tipo == "patear" and intencion.detalle in PASOS:
                
                # Ver si puede patear la pelota en el tick actual basado en su agility
                paso_suficiente_tiempo = jugador.puede_patear_en_tick(estado.tick_actual)
                # Verificar si puede patear la pelota segun la distancia que esta desde la pelota
                alcance_suficiente = puede_patear(
                    jugador.posicion_tick,
                    estado.posicion_pelota,
                    jugador.pacss,
                )

                # Verificar rango de alcance (control) y recuperacion de agility
                if paso_suficiente_tiempo and alcance_suficiente:
                    dx, dy = PASOS[intencion.detalle]
                    impulso = pymunk.Vec2d(dx, dy) * (jugador.pacss.power * intencion.porcentaje / 100.0)
                    pelota.apply_impulse_at_local_point(impulso, (0, 0))
                    
                    # Registrar el tick actual de la patada
                    jugador.registrar_patada(estado.tick_actual)
                
            else:
                cuerpo.velocity = (0, 0) # Quieto si no hace nada

        # Limitar antes y después del paso cubre impulsos y velocidades de colisión.
        self._limitar_velocidades(estado)

        # 2. Avanzar la física de Pymunk (aquí ocurren choques, empujes por strength, rebotes y rozamiento)
        for _ in range(4):
            self.espacio.step(1.0 / 240.0)

        self._limitar_velocidades(estado)

        # 3. Detectar goles antes de limitar las posiciones al campo.
        goles = self._detectar_goles(estado, pelota.position)

        # 4. Actualizar el estado del juego
        dic_pos_jugadores = {
            id_jugador: self._posicion_entera(self.cuerpos_jugadores[id_jugador].position)
            for id_jugador in intenciones
        }
        estado.reposicionar(self._posicion_entera(pelota.position), dic_pos_jugadores)

        return goles

    def _crear_paredes(self):
        y_arco_min = ANCHO_CANCHA / 2 - LARGO_ARCOS
        y_arco_max = ANCHO_CANCHA / 2 + LARGO_ARCOS
        paredes = [
            pymunk.Segment(self.espacio.static_body, (0, 0), (0, y_arco_min), RADIO_PARED),
            pymunk.Segment(self.espacio.static_body, (0, y_arco_max), (0, ANCHO_CANCHA), RADIO_PARED),
            pymunk.Segment(self.espacio.static_body, (LARGO_CANCHA, 0), (LARGO_CANCHA, y_arco_min), RADIO_PARED),
            pymunk.Segment(self.espacio.static_body, (LARGO_CANCHA, y_arco_max), (LARGO_CANCHA, ANCHO_CANCHA), RADIO_PARED),
            pymunk.Segment(self.espacio.static_body, (0, 0), (LARGO_CANCHA, 0), RADIO_PARED),
            pymunk.Segment(self.espacio.static_body, (0, ANCHO_CANCHA), (LARGO_CANCHA, ANCHO_CANCHA), RADIO_PARED),
        ]
        limites_arcos = [
            pymunk.Segment(
                self.espacio.static_body,
                (0, y_arco_min),
                (0, y_arco_max),
                RADIO_PARED,
            ),
            pymunk.Segment(
                self.espacio.static_body,
                (LARGO_CANCHA, y_arco_min),
                (LARGO_CANCHA, y_arco_max),
                RADIO_PARED,
            ),
        ]
        for pared in paredes:
            pared.collision_type = TIPO_COLISION_PARED
            pared.elasticity = RESTITUCION_PARED

        for limite_arco in limites_arcos:
            limite_arco.collision_type = TIPO_COLISION_PARED
            limite_arco.elasticity = RESTITUCION_PARED
            limite_arco.filter = pymunk.ShapeFilter(
                categories=CATEGORIA_PARED,
                mask=CATEGORIA_JUGADOR,
            )

        self.espacio.add(*paredes, *limites_arcos)
    
    def _crear_cuerpo_pelota(self, pos_inicial):
        masa = MASA_PELOTA
        radio = RADIO_PELOTA
        momento = pymunk.moment_for_circle(masa, 0, radio, (0,0))

        cuerpo =  pymunk.Body(masa, momento)
        cuerpo.position = pos_inicial

        forma = pymunk.Circle(cuerpo, radio, (0, 0))
        forma.collision_type = TIPO_COLISION_PELOTA
        forma.filter = pymunk.ShapeFilter(categories=CATEGORIA_PELOTA)
        forma.elasticity = 0.95
        forma.friction = 0.2 #roce con el suelo

        self.espacio.add(cuerpo, forma)
        return cuerpo

    def _crear_cuerpo_jugador(self, pos_inicial, strength):
        masa = MASA_JUGADOR + strength * MASA_POR_PUNTO_STRENGTH
        radio = RADIO_JUGADOR

        cuerpo = pymunk.Body(masa, math.inf)
        cuerpo.position = pos_inicial

        forma = pymunk.Circle(cuerpo, radio, (0, 0))
        forma.collision_type = TIPO_COLISION_JUGADOR
        forma.filter = pymunk.ShapeFilter(categories=CATEGORIA_JUGADOR)
        forma.elasticity = 0.0
        forma.friction = 0.5

        self.espacio.add(cuerpo, forma)
        return cuerpo

    def _limitar_velocidades(
        self,
        estado: EstadoPartido,
    ) -> None:
        cuerpos = [
            (
                self.cuerpo_pelota,
                VELOCIDAD_MAXIMA_PELOTA,
                VELOCIDAD_MINIMA_PELOTA,
            ),
            *(
                (
                    cuerpo,
                    estado.jugador(id_jugador).pacss.speed,
                    0.0,
                )
                for id_jugador, cuerpo in self.cuerpos_jugadores.items()
            ),
        ]
        for cuerpo, velocidad_maxima, velocidad_minima in cuerpos:
            velocidad = cuerpo.velocity
            if velocidad.length > velocidad_maxima:
                cuerpo.velocity = velocidad.normalized() * velocidad_maxima
            elif velocidad.length < velocidad_minima:
                cuerpo.velocity = (0, 0)

    def _rebote_intenso_en_pared(
        self,
        arbiter: pymunk.Arbiter,
        _espacio: pymunk.Space,
        _datos: dict,
    ) -> bool:
        pelota_en_colision = next(
            (
                forma.body
                for forma in arbiter.shapes
                if forma.collision_type == TIPO_COLISION_PELOTA
            ),
            None,
        )
        if (
            pelota_en_colision is not None
            and self._pelota_en_zona_de_arco(pelota_en_colision.position)
        ):
            return False

        arbiter.restitution = RESTITUCION_PARED
        return True

    @staticmethod
    def _pelota_en_zona_de_arco(posicion: pymunk.Vec2d) -> bool:
        semiancho_arco_util = LARGO_ARCOS - RADIO_PARED - RADIO_PELOTA
        if not (
            ANCHO_CANCHA / 2 - semiancho_arco_util
            <= posicion.y
            <= ANCHO_CANCHA / 2 + semiancho_arco_util
        ):
            return False

        distancia_de_pared = RADIO_PARED + RADIO_PELOTA
        return (
            -distancia_de_pared <= posicion.x <= distancia_de_pared
            or LARGO_CANCHA - distancia_de_pared
            <= posicion.x
            <= LARGO_CANCHA + distancia_de_pared
        )

    @staticmethod
    def _posicion_entera(posicion: pymunk.Vec2d) -> Posicion:
        x, y = round(posicion.x), round(posicion.y)
        return Posicion(
            min(LARGO_CANCHA, max(0, x)),
            min(ANCHO_CANCHA, max(0, y)),
        )

    def sincronizar_estado(
        self,
        estado: EstadoPartido,
        *,
        jugadores_a_recrear=(),
    ) -> None:
        self.cuerpo_pelota.position = tuple(estado.posicion_pelota)
        self.cuerpo_pelota.velocity = (0, 0)
        for id_jugador in jugadores_a_recrear:
            cuerpo_anterior = self.cuerpos_jugadores[id_jugador]
            self.espacio.remove(*cuerpo_anterior.shapes, cuerpo_anterior)
            jugador = estado.jugador(id_jugador)
            self.cuerpos_jugadores[id_jugador] = (
                self._crear_cuerpo_jugador(
                    jugador.posicion_tick,
                    jugador.pacss.strength,
                )
            )

        for equipo in estado.equipos:
            for jugador in equipo.jugadores:
                cuerpo = self.cuerpos_jugadores[jugador.id_jugador]
                cuerpo.position = tuple(jugador.posicion_tick)
                cuerpo.velocity = (0, 0)
                forma = next(
                    forma
                    for forma in cuerpo.shapes
                    if isinstance(forma, pymunk.Circle)
                )
                forma.filter = (
                    pymunk.ShapeFilter(categories=CATEGORIA_JUGADOR)
                    if jugador.es_titular
                    else pymunk.ShapeFilter(mask=0)
                )
                self.espacio.reindex_shapes_for_body(cuerpo)

    def _detectar_goles(
        self,
        estado: EstadoPartido,
        posicion_pelota=None,
    ) -> List[Gol]:
        pelota_x, pelota_y = posicion_pelota or estado.posicion_pelota
        semiancho_arco_util = LARGO_ARCOS - RADIO_PARED - RADIO_PELOTA
        if semiancho_arco_util <= 0:
            return []

        goles = []
        for equipo in estado.equipos:
            (x_arco, y_arco) = equipo.arco_contrincante
            y_arco_min = y_arco - semiancho_arco_util
            y_arco_max = y_arco + semiancho_arco_util
            pelota_cruzo_linea = (
                pelota_x >= x_arco + RADIO_PARED + RADIO_PELOTA
                if x_arco == LARGO_CANCHA
                else pelota_x <= x_arco - RADIO_PARED - RADIO_PELOTA
            )

            if pelota_cruzo_linea and y_arco_min <= pelota_y <= y_arco_max:
                goles.append(Gol(equipo.id_club))
        return goles
    