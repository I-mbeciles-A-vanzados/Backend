import pymunk
from dataclasses import dataclass
from typing import Dict, List, Mapping
from ..cerebro.contexto_ejecucion import Intencion
from ..cerebro.comportamiento.primitivas import PASOS

@dataclass(frozen=True)
class Gol:
    id_club: int

class MotorDeJuego:
    def __init__(self, espacio: pymunk.Space):
        self.espacio = espacio

    def resolver(self, estado, intenciones: Mapping[int, Intencion]) -> List[Gol]:
        # 1. Mover o patear según intenciones de cada jugador
        for i, intencion in intenciones.items():
            jugador = estado.jugador(i)
            cuerpo = jugador.cuerpo_pymunk
            
            if intencion.tipo == "mover" and intencion.detalle in PASOS:
                dx, dy = PASOS[intencion.detalle]
                vel = jugador.pacss.speed * (intencion.porcentaje / 100.0)
                cuerpo.velocity = (dx * vel, dy * vel)
                
            elif intencion.tipo == "patear" and intencion.detalle in PASOS:
                pelota = estado.pelota_pymunk
                
                # Calcular cooldown basado en agility (a mayor agility, menor espera en ticks)
                cooldown_ticks = max(1, 11 - (jugador.pacss.agility // 10))
                ultimo_tick = getattr(jugador, "ultimo_tick_patada", 0)
                paso_suficiente_tiempo = (estado.tick_actual - ultimo_tick) >= cooldown_ticks

                # Verificar rango de alcance y cooldown
                if paso_suficiente_tiempo and cuerpo.position.get_distance(pelota.position) < 30:
                    dx, dy = PASOS[intencion.detalle]
                    impulso = pymunk.Vec2d(dx, dy) * (jugador.pacss.power * intencion.porcentaje / 100.0)
                    pelota.apply_impulse_at_local_point(impulso, (0, 0))
                    
                    # Registrar el tick actual de la patada
                    jugador.ultimo_tick_patada = estado.tick_actual
                
                # Si patea pero no cumple el cooldown o distancia, frena o mantiene inercia según prefieras
                cuerpo.velocity = (0, 0)
            else:
                cuerpo.velocity = (0, 0) # Quieto si no hace nada

        # 2. Avanzar la física de Pymunk (aquí ocurren choques, empujes por strength, rebotes y rozamiento)
        self.espacio.step(1.0 / 60.0)

        # 3. Sincronizar posiciones físicas con el estado del juego
        estado.sincronizar_desde_fisica()

        # 4. Detectar goles de forma simple por coordenadas de la pelota
        return self._detectar_goles(estado)

    @staticmethod
    def _detectar_goles(estado) -> List[Gol]:
        pelota_pos = estado.posicion_pelota
        goles = []
        for equipo in estado.equipos:
            if equipo.arco_contrincante.x_min <= pelota_pos.x <= equipo.arco_contrincante.x_max and \
               equipo.arco_contrincante.y_min <= pelota_pos.y <= equipo.arco_contrincante.y_max:
                goles.append(Gol(equipo.id_club))
        return goles