from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.ui.flujo import cerrar_sesion, continuar_tras_ingreso
from registerdoc.ui.formulario import agregar_campo
from registerdoc.ui.pantalla import Pantalla

if TYPE_CHECKING:
    from registerdoc.ui.aplicacion import Aplicacion

AYUDA_NUEVA = "Mínimo 8 caracteres. Evite claves comunes y su propio usuario."


class PantallaCambioClave(Pantalla):
    """Cambio obligatorio de clave: se muestra a quien entro con una clave temporal.

    No se puede ir a ninguna otra parte hasta elegir una clave propia; la unica otra salida
    es cerrar la sesion. Las reglas de la clave y el conteo de intentos son del servicio.
    """

    def __init__(self, padre: ttk.Frame, app: Aplicacion) -> None:
        super().__init__(padre, app)
        self._actual = tk.StringVar()
        self._nueva = tk.StringVar()
        self._confirmacion = tk.StringVar()

        ttk.Label(self, text="Cambio de clave obligatorio", font=("Segoe UI", 18, "bold")).pack(
            pady=(16, 4)
        )
        ttk.Label(
            self,
            text=(
                "Ingresó con una clave temporal. Para continuar, elija una clave "
                "propia que solo usted conozca."
            ),
            wraplength=520,
            justify="center",
        ).pack(pady=(0, 16))

        formulario = ttk.Frame(self)
        formulario.pack()
        self._entradas = [
            agregar_campo(formulario, 0, "Clave temporal", self._actual, secreto=True),
            agregar_campo(formulario, 2, "Clave nueva", self._nueva, AYUDA_NUEVA, secreto=True),
            agregar_campo(formulario, 4, "Confirmar clave", self._confirmacion, "", secreto=True),
        ]
        for entrada in self._entradas:
            entrada.bind("<Return>", lambda _evento: self._guardar())

        botones = ttk.Frame(self)
        botones.pack(pady=(24, 0))
        ttk.Button(botones, text="Cambiar clave", command=self._guardar).pack(side="left")
        ttk.Button(botones, text="Cerrar sesión", command=self._cerrar).pack(
            side="left", padx=(12, 0)
        )
        self._entradas[0].focus_set()

    def _guardar(self) -> None:
        sesion = self.app.contexto.exigir_sesion()
        resultado = self.intentar(
            lambda: self._cambiar(sesion),
            al_fallar=self._tras_fallo,
            lento=True,  # verificar y guardar la clave tarda a proposito
        )
        if not resultado.ok or resultado.valor is None:
            return
        self._limpiar()
        messagebox.showinfo(
            "Cambio de clave", "Su clave fue cambiada correctamente.", parent=self.app
        )
        continuar_tras_ingreso(self.app, resultado.valor)

    def _cambiar(self, sesion: SesionUsuario) -> SesionUsuario:
        # La confirmacion solo evita errores de tipeo: se revisa antes de llamar al servicio,
        # asi un descuido al escribir no cuenta como intento fallido.
        if self._nueva.get() != self._confirmacion.get():
            raise ValueError("La clave nueva y su confirmación no coinciden.")
        return self.app.contexto.autenticacion.cambiar_clave(
            sesion, self._actual.get(), self._nueva.get()
        )

    def _limpiar(self) -> None:
        for variable in (self._actual, self._nueva, self._confirmacion):
            variable.set("")

    def _tras_fallo(self) -> None:
        self._limpiar()
        self._entradas[0].focus_set()

    def _cerrar(self) -> None:
        cerrar_sesion(self.app)
