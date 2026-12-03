from __future__ import annotations

from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from registerdoc.ui.aplicacion import Aplicacion


class Pantalla(ttk.Frame):
    """Base de todas las pantallas: un marco que vive dentro de la ventana principal.

    Cada pantalla recibe la aplicacion (`self.app`) para pedir un cambio de pantalla o
    mostrar un error, y el contexto con los servicios (`self.app.contexto`).
    """

    def __init__(self, padre: ttk.Frame, app: Aplicacion) -> None:
        super().__init__(padre, padding=24)
        self.app = app
