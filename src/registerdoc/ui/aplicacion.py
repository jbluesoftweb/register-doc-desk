import sqlite3
import tkinter as tk
from tkinter import ttk

from registerdoc.db.migraciones import version_actual
from registerdoc.ui.geometria import calcular_geometria

TITULO = "Registro de Documentos - JBlueSoft"
ANCHO_INICIAL = 1000
ALTO_INICIAL = 650
ANCHO_MINIMO = 800
ALTO_MINIMO = 500


class Aplicacion(tk.Tk):
    """Ventana principal. Vive durante toda la ejecucion; las pantallas iran dentro de ella."""

    def __init__(self, conexion: sqlite3.Connection) -> None:
        super().__init__()
        self._conexion = conexion
        self.title(TITULO)
        self.minsize(ANCHO_MINIMO, ALTO_MINIMO)
        self.geometry(
            calcular_geometria(
                self.winfo_screenwidth(), self.winfo_screenheight(), ANCHO_INICIAL, ALTO_INICIAL
            )
        )
        self._construir()

    def _construir(self) -> None:
        marco = ttk.Frame(self, padding=24)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text=TITULO, font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(
            marco, text=f"Base de datos lista (version {version_actual(self._conexion)})."
        ).pack(anchor="w", pady=(8, 0))
        ttk.Button(marco, text="Salir", command=self.destroy).pack(anchor="w", pady=(24, 0))
