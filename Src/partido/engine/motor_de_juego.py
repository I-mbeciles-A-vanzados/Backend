import pymunk
from dataclasses import dataclass
from typing import Dict, List, Mapping
from ..cerebro.contexto_ejecucion import Intencion
from ..cerebro.comportamiento.primitivas import PASOS, puede_patear
from Src.partido.modelos.cancha import LARGO_ARCOS, ANCHO_PAREDES
from Src.partido.modelos.estado_partido import EstadoPartido
import math
""""
PROBLEMAS:
1. sacar de estado partido fijar_movimiento de pelota
2. actualizar tests
3. actualizar director de partido
"""

MASA_JUGADOR = 3
MASA_PELOTA = 1

RADIO_PELOTA = 1
RADIO_JUGADOR = 2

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
        self.espacio.damping = 0.95 # los objetos van a conservar el 95% de su movimiento en cada paso

        # ------ 2. CREAR PAREDES DE CANCHA --------
        self._crear_paredes()

        # ------ 3. CREAR JUGADORES Y PELOTA --------
        # Crear cuerpo de pelota
        self.cuerpo_pelota = self._crear_cuerpo_pelota(estado.posicion_pelota)

        # Crear los cuerpos de los jugadores mapeados por su ID
        self.cuerpos_jugadores = {}
        for equipo in estado.equipos:
            for jugador in equipo.jugadores:
                cuerpo = self._crear_cuerpo_jugador(jugador.posicion_tick)
                self.cuerpos_jugadores[jugador.id_jugador] = cuerpo

    def resolver(self, estado, intenciones: Mapping[int, Intencion]) -> List[Gol]:
        # crear diccionario de las posiciones de los jugadores para pasarle a estado en reposicionar
        dic_pos_jugadores = {}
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
                alcance_suficiente = puede_patear(cuerpo.position, pelota.position, jugador.pacss)

                # Verificar rango de alcance (control) y recuperacion de agility
                if paso_suficiente_tiempo and alcance_suficiente:
                    dx, dy = PASOS[intencion.detalle]
                    impulso = pymunk.Vec2d(dx, dy) * (jugador.pacss.power * intencion.porcentaje / 100.0)
                    pelota.apply_impulse_at_local_point(impulso, (0, 0))
                    
                    # Registrar el tick actual de la patada
                    jugador.registrar_patada(estado.tick_actual)
                
            else:
                cuerpo.velocity = (0, 0) # Quieto si no hace nada

            # actualizar diccionario con la nueva posicion del jugador
            dic_pos_jugadores[id_jugador] = cuerpo.position

        # verificamos el limite de velociada para garantizar que no recorra una distancia execesiva durante el paso
        self._verificar_limite_velocidad

        # 2. Avanzar la física de Pymunk (aquí ocurren choques, empujes por strength, rebotes y rozamiento)
        self.espacio.step(1.0 / 60.0)

        # verificamos el limite de velocidad ya que podria haber aumentado debido a rebotes durante el step
        # de esta forma la velocidad final de la pelota en cada tick siempre queda dentro de un rango manejable
        self._verificar_limite_velocidad

        # 3. Actualizar el estado del juego
        estado.reposicionar(pelota.position, dic_pos_jugadores)

        # 4. Detectar goles de forma simple por coordenadas de la pelota
        return self._detectar_goles(estado)

    def _crear_paredes(self):
        pared_izq = pymunk.Segment(self.espacio.static_body, (0, 0), (0, 50), ANCHO_PAREDES)
        pared_izq.elasticity = 0.8 #esto hace que los bodys reboten contra la pared
        
        pared_der = pymunk.Segment(self.espacio.static_body, (100, 0), (100, 50), ANCHO_PAREDES)
        pared_der.elasticity = 0.8 #esto hace que los bodys reboten contra la pared

        pared_arriba = pymunk.Segment(self.espacio.static_body, (0, 0), (100, 0), ANCHO_PAREDES)
        pared_arriba.elasticity = 0.8 #esto hace que los bodys reboten contra la pared

        pared_abajo = pymunk.Segment(self.espacio.static_body, (0, 50), (100, 50), ANCHO_PAREDES)
        pared_abajo.elasticity = 0.8 #esto hace que los bodys reboten contra la pared
        
        #agregar paredes al espacio
        self.espacio.add(pared_izq, pared_der, pared_abajo, pared_arriba)
    
    def _crear_cuerpo_pelota(self, pos_inicial):
        masa = MASA_PELOTA
        radio = RADIO_PELOTA
        momento = pymunk.moment_for_circle(masa, 0, radio, (0,0))

        cuerpo =  pymunk.Body(masa, momento)
        cuerpo.position = pos_inicial

        forma = pymunk.Circle(cuerpo, radio, (0, 0))
        forma.elasticity = 0.9 #rebota mucho
        forma.friction = 0.2 #roce con el suelo

        self.espacio.add(cuerpo, forma)
        return cuerpo

    def _crear_cuerpo_jugador(self, pos_inicial):
        masa = MASA_JUGADOR
        radio = RADIO_JUGADOR

        cuerpo = pymunk.Body(masa, math.inf)
        cuerpo.position = pos_inicial

        forma = pymunk.Circle(cuerpo, radio, (0, 0))
        forma.elasticity = 0.4 #rebote moderado al chocar con otros
        forma.friction = 0.5

        self.espacio.add(cuerpo, forma)
        return cuerpo

    def _verificar_limite_velocidad(self):
        # verificar que la velocidad de la pelota este entre el maximo y minimo
        vel_actual = self.pelota.velocity
        if vel_actual.length > VELOCIDAD_MAXIMA_PELOTA:
            # Frena la pelota al máximo permitido manteniendo su dirección exacta
            self.pelota.velocity = vel_actual.normalized() * VELOCIDAD_MAXIMA_PELOTA
        elif vel_actual.length < VELOCIDAD_MINIMA_PELOTA:
            # Detiene por completo la pelota si el movimiento es imperceptible
            self.pelota.velocity = (0, 0)
    
    @staticmethod
    def _detectar_goles(estado) -> List[Gol]:
        pelota_pos = estado.posicion_pelota
        goles = []
        for equipo in estado.equipos:
            # calcular las posiciones de los 2 arcos
            (x_arco, y_arco) = equipo.arco_contrincante
            y_arco_min = y_arco - LARGO_ARCOS
            y_arco_max = y_arco + LARGO_ARCOS

            # detectar goles
            if x_arco <= pelota_pos.x <= x_arco and y_arco_min <= pelota_pos.y <= y_arco_max:
                goles.append(Gol(equipo.id_club))
        return goles
    