import sqlite3


class RegistroDuplicadoError(Exception):
    """Se intento guardar un valor que ya existe y debe ser unico."""


class RegistroNoEncontradoError(Exception):
    """Se intento modificar un registro que no existe."""


def es_duplicado(error: sqlite3.IntegrityError) -> bool:
    """Indica si un error de integridad se debe a una restriccion UNIQUE."""
    return "UNIQUE" in str(error)
