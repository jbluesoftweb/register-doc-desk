import tkinter as tk
from collections.abc import Sequence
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


def agregar_lista(
    formulario: ttk.Frame,
    fila: int,
    etiqueta: str,
    variable: tk.StringVar,
    valores: Sequence[str] = (),
    ayuda: str = "",
) -> ttk.Combobox:
    """Como `agregar_campo`, pero con una lista desplegable de la que solo se puede elegir."""
    ttk.Label(formulario, text=etiqueta).grid(row=fila, column=0, sticky="e", padx=(0, 12))
    lista = ttk.Combobox(
        formulario, textvariable=variable, values=list(valores), state="readonly", width=34
    )
    lista.grid(row=fila, column=1, sticky="ew", pady=(8, 0))
    if ayuda:
        ttk.Label(formulario, text=ayuda, foreground="gray40").grid(
            row=fila + 1, column=1, sticky="w"
        )
    return lista


def agregar_texto_largo(
    formulario: ttk.Frame, fila: int, etiqueta: str, alto: int = 5, ayuda: str = ""
) -> tk.Text:
    """Un cuadro de varias lineas para textos largos. Se lee con `.get("1.0", "end-1c")`."""
    ttk.Label(formulario, text=etiqueta).grid(row=fila, column=0, sticky="ne", padx=(0, 12))
    texto = tk.Text(
        formulario,
        width=36,
        height=alto,
        wrap="word",
        font="TkDefaultFont",
        relief="solid",
        borderwidth=1,
    )
    texto.grid(row=fila, column=1, sticky="ew", pady=(8, 0))
    # En un cuadro de varias lineas, Tab escribiria un tabulador: se cambia para que mueva el foco.
    texto.bind("<Tab>", _enfocar_siguiente)
    texto.bind("<Shift-Tab>", _enfocar_anterior)
    if ayuda:
        ttk.Label(formulario, text=ayuda, foreground="gray40").grid(
            row=fila + 1, column=1, sticky="w"
        )
    return texto


def _enfocar_siguiente(evento: tk.Event) -> str:
    evento.widget.tk_focusNext().focus_set()
    return "break"  # evita la accion normal de la tecla


def _enfocar_anterior(evento: tk.Event) -> str:
    evento.widget.tk_focusPrev().focus_set()
    return "break"
