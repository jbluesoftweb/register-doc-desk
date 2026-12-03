import sqlite3
from pathlib import Path

from registerdoc.db.conexion import EN_MEMORIA, conectar
from registerdoc.db.esquema import ESQUEMA_V1
from registerdoc.db.semillas import SEMILLAS_V2

# La migracion N esta en la posicion N-1. Para cambiar el esquema en el futuro
# se AGREGA una migracion nueva al final; las anteriores nunca se modifican.
MIGRACIONES = (ESQUEMA_V1, SEMILLAS_V2)


class VersionNoSoportadaError(RuntimeError):
    """La base de datos pertenece a una version mas nueva que la aplicacion."""


def version_actual(conexion: sqlite3.Connection) -> int:
    return conexion.execute("PRAGMA user_version").fetchone()[0]


def version_esperada() -> int:
    return len(MIGRACIONES)


def migrar(conexion: sqlite3.Connection) -> int:
    """Lleva la base de datos a la version mas reciente y devuelve esa version."""
    actual = version_actual(conexion)
    esperada = version_esperada()

    if actual > esperada:
        raise VersionNoSoportadaError(
            f"La base de datos es de la version {actual} y esta aplicacion solo "
            f"entiende hasta la {esperada}. Actualiza la aplicacion."
        )

    for numero in range(actual + 1, esperada + 1):
        _aplicar(conexion, numero, MIGRACIONES[numero - 1])
    return esperada


def _aplicar(conexion: sqlite3.Connection, numero: int, sentencias: tuple[str, ...]) -> None:
    """Aplica una migracion completa o no aplica nada (transaccion unica)."""
    try:
        conexion.execute("BEGIN")
        for sentencia in sentencias:
            conexion.execute(sentencia)
        conexion.execute(f"PRAGMA user_version = {int(numero)}")
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise


def abrir_base_datos(ruta: str | Path = EN_MEMORIA) -> sqlite3.Connection:
    """Abre la base de datos y la deja actualizada a la version vigente."""
    conexion = conectar(ruta)
    try:
        migrar(conexion)
    except Exception:
        conexion.close()
        raise
    return conexion
