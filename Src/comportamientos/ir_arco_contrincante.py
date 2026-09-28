def comportamiento():
    mi_x, mi_y = obtener_mi_posicion()
    arco_x, arco_y = POSICION_ARCO_CONTRINCANTE

    if mi_x < arco_x:
        caminar_hacia("adelante")
    elif mi_x > arco_x:
        caminar_hacia("atrás")
    elif mi_y < arco_y:
        caminar_hacia("arriba")
    elif mi_y > arco_y:
        caminar_hacia("abajo")
