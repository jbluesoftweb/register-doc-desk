from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

from registerdoc.ui.flujo import continuar_tras_ingreso
from registerdoc.ui.formulario import agregar_campo
from registerdoc.ui.pantalla import Pantalla

if TYPE_CHECKING:
    from registerdoc.ui.aplicacion import Aplicacion


class PantallaLogin(Pantalla):
    """Inicio de sesion. Las reglas (bloqueo por intentos, bitacora) las aplica el servicio."""

    def __init__(self, padre: ttk.Frame, app: Aplicacion) -> None:
        super().__init__(padre, app)
        self._usuario = tk.StringVar()
        self._clave = tk.StringVar()

        ttk.Label(self, text="Registro de Documentos", font=("Segoe UI", 20, "bold")).pack(
            pady=(40, 4)
        )
        ttk.Label(self, text="Inicie sesión para continuar").pack(pady=(0, 24))

        formulario = ttk.Frame(self)
        formulario.pack()
        self._entradas = [
            agregar_campo(formulario, 0, "Usuario", self._usuario),
            agregar_campo(formulario, 2, "Clave", self._clave, secreto=True),
        ]
        for entrada in self._entradas:
            entrada.bind("<Return>", lambda _evento: self._ingresar())

        ttk.Button(self, text="Ingresar", command=self._ingresar).pack(pady=(24, 0))
        self._entradas[0].focus_set()

    def _ingresar(self) -> None:
        autenticacion = self.app.contexto.autenticacion
        resultado = self.intentar(
            lambda: autenticacion.iniciar_sesion(self._usuario.get(), self._clave.get()),
            al_fallar=self._tras_fallo,
            lento=True,  # verificar la clave tarda a proposito (medio segundo)
        )
        if not resultado.ok or resultado.valor is None:
            return
        self._clave.set("")
        continuar_tras_ingreso(self.app, resultado.valor)

    def _tras_fallo(self) -> None:
        self._clave.set("")
        self._entradas[1].focus_set()
