from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

from registerdoc.ui.pantalla import Pantalla
from registerdoc.ui.pantallas.prueba import PantallaPrueba

if TYPE_CHECKING:
    from registerdoc.ui.aplicacion import Aplicacion

AYUDA_USUARIO = "Letras minúsculas, números, punto, guion y guion bajo (3 a 30 caracteres)."
AYUDA_CLAVE = "Mínimo 8 caracteres. Evite claves comunes y su propio usuario."


class PantallaConfiguracionInicial(Pantalla):
    """Se muestra solo la primera vez, cuando no existe ningun usuario.

    Crea al primer usuario, con rol SISTEMAS. No hay usuario ni clave de fabrica.
    """

    def __init__(self, padre: ttk.Frame, app: Aplicacion) -> None:
        super().__init__(padre, app)
        self._usuario = tk.StringVar()
        self._nombre = tk.StringVar()
        self._clave = tk.StringVar()
        self._confirmacion = tk.StringVar()

        ttk.Label(self, text="Configuración inicial", font=("Segoe UI", 18, "bold")).pack(
            pady=(16, 4)
        )
        ttk.Label(
            self,
            text=(
                "Es la primera vez que se usa el sistema. Cree el usuario SISTEMAS, "
                "que administra todo lo demás."
            ),
            wraplength=520,
            justify="center",
        ).pack(pady=(0, 16))

        formulario = ttk.Frame(self)
        formulario.pack()
        self._entradas = [
            self._agregar_campo(formulario, 0, "Usuario", self._usuario, AYUDA_USUARIO),
            self._agregar_campo(formulario, 2, "Nombre completo", self._nombre, ""),
            self._agregar_campo(formulario, 4, "Clave", self._clave, AYUDA_CLAVE, secreto=True),
            self._agregar_campo(
                formulario, 6, "Confirmar clave", self._confirmacion, "", secreto=True
            ),
        ]
        for entrada in self._entradas:
            entrada.bind("<Return>", lambda _evento: self._guardar())

        ttk.Button(self, text="Crear usuario", command=self._guardar).pack(pady=(20, 8))
        ttk.Label(
            self,
            text="Guarde esta clave en un lugar seguro: no se puede ver después.",
            foreground="gray40",
        ).pack()
        self._entradas[0].focus_set()

    def _agregar_campo(
        self,
        formulario: ttk.Frame,
        fila: int,
        etiqueta: str,
        variable: tk.StringVar,
        ayuda: str,
        secreto: bool = False,
    ) -> ttk.Entry:
        ttk.Label(formulario, text=etiqueta).grid(row=fila, column=0, sticky="e", padx=(0, 12))
        entrada = ttk.Entry(
            formulario, textvariable=variable, width=36, show="•" if secreto else ""
        )
        entrada.grid(row=fila, column=1, sticky="ew", pady=(8, 0))
        if ayuda:
            ttk.Label(formulario, text=ayuda, foreground="gray40").grid(
                row=fila + 1, column=1, sticky="w"
            )
        return entrada

    def _guardar(self) -> None:
        try:
            self.app.contexto.configuracion.crear_primer_usuario(
                self._usuario.get(),
                self._nombre.get(),
                self._clave.get(),
                self._confirmacion.get(),
            )
        except Exception as error:
            self.app.mostrar_error(error)
            self._clave.set("")
            self._confirmacion.set("")
            self._entradas[2].focus_set()
            return
        self._clave.set("")
        self._confirmacion.set("")
        messagebox.showinfo(
            "Configuración inicial",
            "El usuario SISTEMAS fue creado correctamente.",
            parent=self.app,
        )
        self.app.mostrar(PantallaPrueba)
