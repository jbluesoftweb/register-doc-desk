class RegistroDuplicadoError(Exception):
    """Se intento guardar un valor que ya existe y debe ser unico."""


class RegistroNoEncontradoError(Exception):
    """Se intento modificar un registro que no existe."""
