# Comportamientos predeterminados para el bot, sólo datos, no more.

BUSCAR_LA_PELOTA_Y_PATEAR = '''
def comportamiento():
    mi_x, mi_y = obtener_mi_posicion()
    pelota_x, pelota_y = obtener_posicion_pelota()
    arco_x, arco_y = obtener_posicion_arco_contrincante()

    if puedo_patear_pelota():
        patear_pelota(100, "adelante" if arco_x > mi_x else "atrás")
    elif mi_x < pelota_x:
        moverse_hacia("adelante", 100)
    elif mi_x > pelota_x:
        moverse_hacia("atrás", 100)
    elif mi_y < pelota_y:
        moverse_hacia("abajo", 100)
    elif mi_y > pelota_y:
        moverse_hacia("arriba", 100)
'''

DEFENDER_EL_ARCO = '''
def comportamiento():
    mi_x, mi_y = obtener_mi_posicion()
    arco_x, arco_y = obtener_posicion_arco_propio()
    companeros = obtener_posicion_companeros()
    contrincantes = obtener_posicion_contrincantes()

    rival_x, rival_y = contrincantes[0]
    distancia_menor = abs(rival_x - arco_x) + abs(rival_y - arco_y)
    for x, y in contrincantes[1:]:
        distancia = abs(x - arco_x) + abs(y - arco_y)
        if distancia < distancia_menor:
            rival_x, rival_y = x, y
            distancia_menor = distancia

    objetivo_x = (arco_x + rival_x) // 2
    objetivo_y = (arco_y + rival_y) // 2

    companero_x, companero_y = companeros[0]
    distancia_companero = abs(companero_x - objetivo_x) + abs(companero_y - objetivo_y)
    for x, y in companeros[1:]:
        distancia = abs(x - objetivo_x) + abs(y - objetivo_y)
        if distancia < distancia_companero:
            companero_x, companero_y = x, y
            distancia_companero = distancia

    if distancia_companero <= 4:
        if objetivo_y <= 6:
            objetivo_y += 6
        elif objetivo_y >= 44:
            objetivo_y -= 6
        elif companero_y < objetivo_y or (
            companero_y == objetivo_y and mi_x <= companero_x
        ):
            objetivo_y += 6
        else:
            objetivo_y -= 6

    if mi_x < objetivo_x:
        moverse_hacia("adelante", 100)
    elif mi_x > objetivo_x:
        moverse_hacia("atrás", 100)
    elif mi_y < objetivo_y:
        moverse_hacia("abajo", 100)
    elif mi_y > objetivo_y:
        moverse_hacia("arriba", 100)
'''

DESMARCARSE_PARA_RECIBIR = '''
def comportamiento():
    mi_x, mi_y = obtener_mi_posicion()
    pelota_x, pelota_y = obtener_posicion_pelota()
    companeros = obtener_posicion_companeros()
    arco_x, arco_y = obtener_posicion_arco_contrincante()

    if puedo_patear_pelota():
        patear_pelota(100, "adelante" if arco_x > mi_x else "atrás")
        return

    companero_x, companero_y = companeros[0]
    distancia_menor = abs(companero_x - pelota_x) + abs(companero_y - pelota_y)
    for x, y in companeros[1:]:
        distancia = abs(x - pelota_x) + abs(y - pelota_y)
        if distancia < distancia_menor:
            companero_x, companero_y = x, y
            distancia_menor = distancia

    avance = 8 if arco_x > companero_x else -8
    objetivo_x = max(0, min(100, companero_x + avance))
    desplazamiento_lateral = 8 if companero_y <= 25 else -8
    objetivo_y = max(0, min(50, companero_y + desplazamiento_lateral))

    if abs(mi_x - objetivo_x) + abs(mi_y - objetivo_y) <= 1:
        if mi_x < pelota_x:
            moverse_hacia("adelante", 100)
        elif mi_x > pelota_x:
            moverse_hacia("atrás", 100)
        elif mi_y < pelota_y:
            moverse_hacia("abajo", 100)
        elif mi_y > pelota_y:
            moverse_hacia("arriba", 100)
        return

    if mi_x < objetivo_x:
        moverse_hacia("adelante", 100)
    elif mi_x > objetivo_x:
        moverse_hacia("atrás", 100)
    elif mi_y < objetivo_y:
        moverse_hacia("abajo", 100)
    elif mi_y > objetivo_y:
        moverse_hacia("arriba", 100)
'''

COMPORTAMIENTOS_DEFAULT = [
    ("Buscar la pelota y patear", BUSCAR_LA_PELOTA_Y_PATEAR),
    ("Defender el arco", DEFENDER_EL_ARCO),
    ("Desmarcarse para recibir", DESMARCARSE_PARA_RECIBIR),
]
