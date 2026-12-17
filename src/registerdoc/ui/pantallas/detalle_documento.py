import tkinter as tk
from collections.abc import Sequence
from tkinter import font, ttk

from registerdoc.ui.geometria import centrar_sobre_padre

TITULO = "Detalle del documento"
ANCHO_VALOR = 480  # pixeles; los valores largos (asunto, motivo) se envuelven en varias lineas


class VentanaDetalleDocumento(tk.Toplevel):
    """Ventana modal que muestra los datos de un documento. Solo muestra: no consulta ni edita.

    Recibe las lineas ya armadas (ver `presentacion_documentos.lineas_detalle`). No es una
    Pantalla: se abre encima de la ventana principal y, mientras esta abierta, la bloquea.
    """

    def __init__(self, padre: tk.Misc, lineas: Sequence[tuple[str, str]]) -> None:
        super().__init__(padre)
        self.title(TITULO)
        self.resizable(False, False)
        self.transient(padre.winfo_toplevel())
        # Se guarda en self: si la fuente solo viviera en una variable local, Python podria
        # liberarla y las etiquetas perderian la negrita.
        self._fuente_negrita = font.nametofont("TkDefaultFont").copy()
        self._fuente_negrita.configure(weight="bold")

        self._construir(lineas)

        # ttk.Button responde a la barra espaciadora, no a Enter: por eso se enlaza aparte.
        self.bind("<Escape>", lambda _evento: self._cerrar())
        self.bind("<Return>", lambda _evento: self._cerrar())
        self.protocol("WM_DELETE_WINDOW", self._cerrar)

        self._centrar(padre.winfo_toplevel())
        self.grab_set()
        self._boton_cerrar.focus_set()

    def _construir(self, lineas: Sequence[tuple[str, str]]) -> None:
        marco = ttk.Frame(self, padding=16)
        marco.pack(fill="both", expand=True)
        for fila, (etiqueta, valor) in enumerate(lineas):
            ttk.Label(marco, text=etiqueta, font=self._fuente_negrita).grid(
                row=fila, column=0, sticky="nw", padx=(0, 16), pady=3
            )
            ttk.Label(marco, text=valor, wraplength=ANCHO_VALOR, justify="left").grid(
                row=fila, column=1, sticky="nw", pady=3
            )
        self._boton_cerrar = ttk.Button(marco, text="Cerrar", command=self._cerrar)
        self._boton_cerrar.grid(row=len(lineas), column=0, columnspan=2, pady=(16, 0))

    def _centrar(self, padre: tk.Misc) -> None:
        self.update_idletasks()  # para que Tk calcule el tamano que necesita la ventana
        x, y = centrar_sobre_padre(
            (padre.winfo_rootx(), padre.winfo_rooty(), padre.winfo_width(), padre.winfo_height()),
            (self.winfo_reqwidth(), self.winfo_reqheight()),
            (self.winfo_screenwidth(), self.winfo_screenheight()),
        )
        self.geometry(f"+{x}+{y}")

    def _cerrar(self) -> None:
        self.grab_release()
        self.destroy()
