class ErrorDeComportamiento(Exception):
    """Posibles errores que pueden venir de un comportamiento."""


# El texto no pudo convertirse en un comportamiento ejecutable
class ErrorDeCargaDeComportamiento(ErrorDeComportamiento):
    def __init__(self, id_comportamiento: int, nombre: str, motivo: str):
        self.id_comportamiento = id_comportamiento
        self.nombre = nombre
        self.motivo = motivo
        super().__init__(
            f"No se pudo cargar el comportamiento '{nombre}' "
            f"(id={id_comportamiento}): {motivo}"
        )

# El código del usuario falló mientras se ejecutaba 
class ErrorDeEjecucionDeComportamiento(ErrorDeComportamiento):
    def __init__(self, id_comportamiento: int, nombre: str, causa: Exception):
        self.id_comportamiento = id_comportamiento
        self.nombre = nombre
        self.causa = causa
        super().__init__(
            f"El comportamiento '{nombre}' (id={id_comportamiento}) "
            f"falló al ejecutarse: {causa!r}"
        )