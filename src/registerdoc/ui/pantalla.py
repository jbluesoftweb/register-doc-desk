from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from tkinter import ttk
from typing import TYPE_CHECKING, Generic, TypeVar

if TYPE_CHECKING:
    from registerdoc.ui.aplicacion import Aplicacion

T = TypeVar("T")


@dataclass(frozen=True)
class Resultado(Generic[T]):
    """Lo que devuelve `Pantalla.intentar`: si la accion salio bien y, en ese caso, su valor."""

    ok: bool
    valor: T | None = None


class Pantalla(ttk.Frame):
    """Base de todas las pantallas: un marco que vive dentro de la ventana principal.

    Cada pantalla recibe la aplicacion (`self.app`) para pedir un cambio de pantalla o
    mostrar un error, y el contexto con los servicios (`self.app.contexto`).
    """

    def __init__(self, padre: ttk.Frame, app: Aplicacion) -> None:
        super().__init__(padre, padding=24)
        self.app = app

    def intentar(
        self,
        accion: Callable[[], T],
        al_fallar: Callable[[], None] | None = None,
        lento: bool = False,
    ) -> Resultado[T]:
        """Ejecuta `accion`; si falla, muestra el error y llama a `al_fallar`.

        Es el patron comun de todas las pantallas: llamar a un servicio, avisar si algo
        salio mal y dejar el formulario listo para reintentar (vaciar claves, mover el cursor).
        Con `lento=True` se muestra el cursor de espera mientras `accion` se ejecuta.
        """
        error: Exception | None = None
        valor: T | None = None
        if lento:
            self._ocupado(True)
        try:
            valor = accion()
        except Exception as fallo:
            error = fallo
        finally:
            if lento:
                self._ocupado(False)
        if error is not None:
            self.app.mostrar_error(error)
            if al_fallar is not None:
                al_fallar()
            return Resultado(ok=False)
        return Resultado(ok=True, valor=valor)

    def _ocupado(self, ocupado: bool) -> None:
        # Cursor de espera; update_idletasks lo dibuja ya, antes de que la accion bloquee.
        self.app.config(cursor="watch" if ocupado else "")
        self.app.update_idletasks()
