def comportamiento():
    mi_x, mi_y = obtener_mi_posicion()
    pelota_x, pelota_y = obtener_posicion_pelota()

    if puedo_patear_pelota():
        patear_pelota(100, "adelante")
    elif mi_x < pelota_x:
        caminar_hacia("adelante")
    elif mi_x > pelota_x:
        caminar_hacia("atrás")
    elif mi_y < pelota_y:
        caminar_hacia("arriba")
    elif mi_y > pelota_y:
        caminar_hacia("abajo")