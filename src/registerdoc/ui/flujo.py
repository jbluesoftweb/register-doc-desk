"""Decisiones de navegacion: a que pantalla se va al entrar y al salir de la sesion.

Los modulos de las pantallas importan este, y este importa las pantallas dentro de cada
funcion (no arriba): asi no se forma un ciclo de importaciones.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from registerdoc.services.autenticacion import SesionUsuario

if TYPE_CHECKING:
    from registerdoc.ui.aplicacion import Aplicacion


def continuar_tras_ingreso(app: Aplicacion, sesion: SesionUsuario) -> None:
    """Guarda la sesion y lleva a la pantalla que corresponde.

    Con clave temporal pendiente, la unica salida es elegir una clave propia.
    """
    from registerdoc.ui.pantallas.cambio_clave import PantallaCambioClave
    from registerdoc.ui.pantallas.inicio import PantallaInicio

    app.contexto.sesion = sesion
    if sesion.debe_cambiar_clave:
        app.mostrar(PantallaCambioClave)
    else:
        app.mostrar(PantallaInicio)


def cerrar_sesion(app: Aplicacion) -> None:
    """Registra el cierre de sesion, olvida la sesion y vuelve al login."""
    from registerdoc.ui.pantallas.login import PantallaLogin

    try:
        app.contexto.terminar_sesion()
    finally:
        # Aunque el registro fallara, la persona vuelve al login (el error se le avisa).
        app.mostrar(PantallaLogin)


def volver_al_inicio(app: Aplicacion) -> None:
    """Vuelve a la pantalla de inicio (la sesion sigue abierta)."""
    from registerdoc.ui.pantallas.inicio import PantallaInicio

    app.mostrar(PantallaInicio)


def ir_a_documentos(app: Aplicacion) -> None:
    """Va a la lista de documentos."""
    from registerdoc.ui.pantallas.documentos import PantallaDocumentos

    app.mostrar(PantallaDocumentos)
