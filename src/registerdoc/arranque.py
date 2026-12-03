import sqlite3
from pathlib import Path

from registerdoc.config import ruta_base_datos
from registerdoc.db.migraciones import abrir_base_datos


def preparar_base_datos(ruta: Path | None = None) -> sqlite3.Connection:
    """Abre la base de datos de la aplicacion (la crea y la actualiza si hace falta)."""
    return abrir_base_datos(ruta if ruta is not None else ruta_base_datos())


def main() -> int:
    """Punto de entrada: prepara la base de datos y abre la ventana principal."""
    # La ventana se importa aqui y no arriba para que el resto del programa (y sus
    # pruebas) funcione aunque no haya pantalla ni Tkinter disponible.
    from registerdoc.ui.aplicacion import Aplicacion

    conexion = preparar_base_datos()
    try:
        Aplicacion(conexion).mainloop()
    finally:
        conexion.close()
    return 0
