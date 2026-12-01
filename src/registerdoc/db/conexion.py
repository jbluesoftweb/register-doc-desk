import sqlite3
from pathlib import Path

EN_MEMORIA = ":memory:"


def conectar(ruta: str | Path = EN_MEMORIA) -> sqlite3.Connection:
    """Abre una conexion a SQLite con las protecciones activadas.

    Con ruta de archivo, crea la carpeta si no existe. Con ":memory:" la base
    vive solo en memoria (se usa en las pruebas).
    """
    if ruta != EN_MEMORIA:
        Path(ruta).parent.mkdir(parents=True, exist_ok=True)

    conexion = sqlite3.connect(ruta)
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON")
    conexion.execute("PRAGMA trusted_schema = OFF")
    return conexion
