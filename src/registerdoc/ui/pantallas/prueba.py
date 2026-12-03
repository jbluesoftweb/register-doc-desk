from __future__ import annotations

from tkinter import ttk
from typing import TYPE_CHECKING

from registerdoc.db.migraciones import version_actual
from registerdoc.ui.flujo import cerrar_sesion
from registerdoc.ui.pantalla import Pantalla

if TYPE_CHECKING:
    from registerdoc.ui.aplicacion import Aplicacion

# PANTALLA TEMPORAL: sirve solo para comprobar a ojo el cambio de pantallas y los cuadros de
# error. Se elimina en el sub-paso 5.6, cuando llegue la pantalla de inicio.


class PantallaPrueba(Pantalla):
    def __init__(self, padre: ttk.Frame, app: Aplicacion, nombre: str = "A") -> None:
        super().__init__(padre, app)
        self._nombre = nombre
        ttk.Label(self, text=f"Pantalla de prueba {nombre}", font=("Segoe UI", 18, "bold")).pack(
            anchor="w"
        )
        version = version_actual(app.contexto.conexion)
        ttk.Label(self, text=f"Base de datos lista (version {version}).").pack(
            anchor="w", pady=(8, 0)
        )
        sesion = app.contexto.sesion
        if sesion is None:
            texto_sesion = "Sin sesión."
        else:
            cambiar = "sí" if sesion.debe_cambiar_clave else "no"
            texto_sesion = (
                f"Sesión: {sesion.username} ({sesion.rol.name}). Debe cambiar clave: {cambiar}."
            )
        ttk.Label(self, text=texto_sesion).pack(anchor="w", pady=(8, 0))
        ttk.Button(self, text="Ir a la otra pantalla", command=self._cambiar).pack(
            anchor="w", pady=(24, 0)
        )
        ttk.Button(self, text="Provocar error esperado", command=self._error_esperado).pack(
            anchor="w", pady=(8, 0)
        )
        ttk.Button(self, text="Provocar error inesperado", command=self._error_inesperado).pack(
            anchor="w", pady=(8, 0)
        )
        ttk.Button(self, text="Cerrar sesión", command=lambda: cerrar_sesion(app)).pack(
            anchor="w", pady=(24, 0)
        )
        ttk.Button(self, text="Salir", command=app.destroy).pack(anchor="w", pady=(8, 0))

    def _cambiar(self) -> None:
        otra = "B" if self._nombre == "A" else "A"
        self.app.mostrar(PantallaPrueba, nombre=otra)

    def _error_esperado(self) -> None:
        self.app.mostrar_error(ValueError("El indicativo es obligatorio"))

    def _error_inesperado(self) -> None:
        raise RuntimeError("falla de prueba")
