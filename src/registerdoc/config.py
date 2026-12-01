import os
from pathlib import Path

NOMBRE_APP = "RegisterDocDesk"
NOMBRE_ARCHIVO_BD = "registerdoc.db"


def carpeta_datos() -> Path:
    """Carpeta donde la aplicacion guarda sus datos (base de datos y respaldos)."""
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / NOMBRE_APP
    return Path.home() / f".{NOMBRE_APP.lower()}"


def ruta_base_datos() -> Path:
    return carpeta_datos() / NOMBRE_ARCHIVO_BD
