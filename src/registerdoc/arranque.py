import sqlite3
from pathlib import Path

from registerdoc.config import carpeta_datos, ruta_base_datos
from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.registro import configurar_registro


def preparar_base_datos(ruta: Path | None = None) -> sqlite3.Connection:
    """Abre la base de datos de la aplicacion (la crea y la actualiza si hace falta)."""
    return abrir_base_datos(ruta if ruta is not None else ruta_base_datos())


def main() -> int:
    """Punto de entrada: prepara el registro y la base de datos y abre la ventana principal."""
    # Estos modulos se importan aqui y no arriba para que el resto del programa (y sus
    # pruebas) funcione aunque no haya pantalla ni Tkinter disponible.
    from registerdoc.ui.aplicacion import Aplicacion
    from registerdoc.ui.contexto import Contexto
    from registerdoc.ui.pantallas.configuracion_inicial import PantallaConfiguracionInicial
    from registerdoc.ui.pantallas.prueba import PantallaPrueba

    configurar_registro(carpeta_datos())
    conexion = preparar_base_datos()
    try:
        contexto = Contexto.crear(conexion)
        aplicacion = Aplicacion(contexto)
        if contexto.configuracion.requiere_configuracion_inicial():
            aplicacion.mostrar(PantallaConfiguracionInicial)
        else:
            aplicacion.mostrar(PantallaPrueba)  # provisional: el inicio de sesion llega en el 5.4
        aplicacion.mainloop()
    finally:
        conexion.close()
    return 0
