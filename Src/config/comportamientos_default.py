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

IR_AL_ARCO = '''
def comportamiento():
    mi_x, mi_y = obtener_mi_posicion()
    arco_x, arco_y = obtener_posicion_arco_contrincante()

    if mi_x < arco_x:
        moverse_hacia("adelante", 100)
    elif mi_x > arco_x:
        moverse_hacia("atrás", 100)
    elif mi_y < arco_y:
        moverse_hacia("abajo", 100)
    elif mi_y > arco_y:
        moverse_hacia("arriba", 100)
'''

IR_AL_MEDIOCAMPO = '''
def comportamiento():
    mi_x, mi_y = obtener_mi_posicion()
    medio_x, medio_y = obtener_posicion_mediocampo()

    if mi_x < medio_x:
        moverse_hacia("adelante", 100)
    elif mi_x > medio_x:
        moverse_hacia("atrás", 100)
    elif mi_y < medio_y:
        moverse_hacia("abajo", 100)
    elif mi_y > medio_y:
        moverse_hacia("arriba", 100)
'''

COMPORTAMIENTOS_DEFAULT = [
    ("Buscar la pelota y patear", BUSCAR_LA_PELOTA_Y_PATEAR),
    ("Ir al arco", IR_AL_ARCO),
    ("Ir al mediocampo", IR_AL_MEDIOCAMPO),
]
