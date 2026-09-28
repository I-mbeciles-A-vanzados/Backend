def comportamiento():
    mi_x, mi_y = obtener_mi_posicion()
    medio_x, medio_y = POSICION_MEDIOCAMPO

    if mi_x < medio_x:
        caminar_hacia("adelante")
    elif mi_x > medio_x:
        caminar_hacia("atrás")
    elif mi_y < medio_y:
        caminar_hacia("arriba")
    elif mi_y > medio_y:
        caminar_hacia("abajo")
