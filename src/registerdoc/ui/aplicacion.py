from __future__ import annotations

import logging
import tkinter as tk
from tkinter import messagebox, ttk
from types import TracebackType

from registerdoc.ui.contexto import Contexto
from registerdoc.ui.errores import describir_error
from registerdoc.ui.geometria import calcular_geometria
from registerdoc.ui.pantalla import Pantalla

TITULO = "Registro de Documentos - JBlueSoft"
ANCHO_INICIAL = 1000
ALTO_INICIAL = 650
ANCHO_MINIMO = 800
ALTO_MINIMO = 500

registro = logging.getLogger(__name__)


class Aplicacion(tk.Tk):
    """Ventana principal. Vive durante toda la ejecucion y muestra una pantalla a la vez."""

    def __init__(self, contexto: Contexto) -> None:
        super().__init__()
        self.contexto = contexto
        self._pantalla: Pantalla | None = None
        self.title(TITULO)
        self.minsize(ANCHO_MINIMO, ALTO_MINIMO)
        self.geometry(
            calcular_geometria(
                self.winfo_screenwidth(), self.winfo_screenheight(), ANCHO_INICIAL, ALTO_INICIAL
            )
        )
        self._maximizar()
        self._contenedor = ttk.Frame(self)
        self._contenedor.pack(fill="both", expand=True)
        self.protocol("WM_DELETE_WINDOW", self.cerrar_ventana)

    def _maximizar(self) -> None:
        """Abre la ventana ocupando toda la pantalla (en Windows). Se puede achicar despues.

        En otros sistemas Tk no conoce este estado: se queda con el tamano inicial centrado.
        """
        try:
            self.state("zoomed")
        except tk.TclError:
            registro.info("Este sistema no permite abrir la ventana maximizada")

    def mostrar(self, clase_pantalla: type[Pantalla], **opciones: object) -> None:
        """Reemplaza la pantalla actual por una nueva de la clase indicada."""
        if self._pantalla is not None:
            self._pantalla.destroy()
        self._pantalla = clase_pantalla(self._contenedor, self, **opciones)
        self._pantalla.pack(fill="both", expand=True)

    def cerrar_ventana(self) -> None:
        """Cierra la aplicacion (la X de la ventana), dejando registrado el cierre de sesion.

        Si el registro falla, la ventana se cierra igual: no se atrapa a la persona.
        """
        try:
            self.contexto.terminar_sesion()
        except Exception:
            registro.exception("No se pudo registrar el cierre de sesion al cerrar la ventana")
        self.destroy()

    def mostrar_error(self, error: BaseException) -> None:
        """Muestra un error en un cuadro de mensaje. Los detalles tecnicos solo van al registro."""
        mensaje = describir_error(error)
        if mensaje.inesperado:
            registro.error("Error inesperado", exc_info=error)
            messagebox.showerror(TITULO, mensaje.texto, parent=self)
        else:
            messagebox.showwarning(TITULO, mensaje.texto, parent=self)

    def report_callback_exception(
        self, exc: type[BaseException], val: BaseException, tb: TracebackType | None
    ) -> None:
        """Tk llama a este metodo cuando falla algo dentro de un boton o evento.

        Sin esto, el error saldria solo por la consola y la persona no veria nada.
        """
        self.mostrar_error(val)
