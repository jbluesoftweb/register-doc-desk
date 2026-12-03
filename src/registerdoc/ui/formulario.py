import tkinter as tk
from tkinter import ttk


def agregar_campo(
    formulario: ttk.Frame,
    fila: int,
    etiqueta: str,
    variable: tk.StringVar,
    ayuda: str = "",
    secreto: bool = False,
) -> ttk.Entry:
    """Agrega una fila al formulario (cuadricula): etiqueta a la izquierda y campo a la derecha.

    Con `ayuda`, el texto explicativo ocupa la fila siguiente (`fila + 1`). Con `secreto`, el
    campo muestra puntos en vez de lo escrito (para claves). Devuelve el campo creado.
    """
    ttk.Label(formulario, text=etiqueta).grid(row=fila, column=0, sticky="e", padx=(0, 12))
    entrada = ttk.Entry(formulario, textvariable=variable, width=36, show="•" if secreto else "")
    entrada.grid(row=fila, column=1, sticky="ew", pady=(8, 0))
    if ayuda:
        ttk.Label(formulario, text=ayuda, foreground="gray40").grid(
            row=fila + 1, column=1, sticky="w"
        )
    return entrada
