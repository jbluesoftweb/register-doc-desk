from __future__ import annotations

from tkinter import ttk
from typing import TYPE_CHECKING

from registerdoc.repositories.documento_repositorio import ResumenDocumentos
from registerdoc.ui.flujo import cerrar_sesion
from registerdoc.ui.menu import opciones_para
from registerdoc.ui.pantalla import Pantalla
from registerdoc.ui.pantallas.documentos import PantallaDocumentos

if TYPE_CHECKING:
    from registerdoc.ui.aplicacion import Aplicacion

# Pantallas a las que lleva cada opcion del menu (por su clave). Se va llenando a medida
# que se construyen; mientras una opcion no tenga pantalla, su boton aparece desactivado.
DESTINOS: dict[str, type[Pantalla]] = {
    "documentos": PantallaDocumentos,
}


class PantallaInicio(Pantalla):
    """Pantalla principal: contadores de documentos y menu segun el rol."""

    def __init__(self, padre: ttk.Frame, app: Aplicacion) -> None:
        super().__init__(padre, app)
        contexto = app.contexto
        sesion = contexto.exigir_sesion()

        cabecera = ttk.Frame(self)
        cabecera.pack(fill="x")
        ttk.Label(cabecera, text="Registro de Documentos", font=("Segoe UI", 18, "bold")).pack(
            side="left"
        )
        ttk.Button(cabecera, text="Cerrar sesión", command=lambda: cerrar_sesion(app)).pack(
            side="right"
        )
        ttk.Label(self, text=f"{sesion.nombre_completo} ({sesion.rol.name.title()})").pack(
            anchor="w", pady=(4, 24)
        )

        resumen = self.intentar(lambda: contexto.documentos.resumen(sesion)).valor
        self._agregar_contadores(resumen)

        ttk.Label(self, text="¿Qué desea hacer?", font=("Segoe UI", 12, "bold")).pack(
            anchor="w", pady=(32, 8)
        )
        for opcion in opciones_para(sesion.rol):
            destino = DESTINOS.get(opcion.clave)
            boton = ttk.Button(
                self,
                text=opcion.texto,
                width=28,
                command=(lambda d=destino: self.app.mostrar(d)) if destino else None,
                state="normal" if destino else "disabled",
            )
            boton.pack(anchor="w", pady=4)

    def _agregar_contadores(self, resumen: ResumenDocumentos | None) -> None:
        # Si no se pudieron leer, ya se mostro el aviso: los contadores quedan en guion.
        anio = "" if resumen is None else f" {resumen.anio}"
        datos = [
            ("Documentos registrados", None if resumen is None else resumen.total),
            (f"Documentos del año{anio}", None if resumen is None else resumen.del_anio),
            ("Documentos anulados", None if resumen is None else resumen.anulados),
        ]
        tarjetas = ttk.Frame(self)
        tarjetas.pack(fill="x")
        for columna, (titulo, valor) in enumerate(datos):
            tarjetas.columnconfigure(columna, weight=1, uniform="tarjeta")
            marco = ttk.LabelFrame(tarjetas, text=titulo, padding=16)
            marco.grid(row=0, column=columna, sticky="ew", padx=(0 if columna == 0 else 12, 0))
            ttk.Label(
                marco, text="—" if valor is None else str(valor), font=("Segoe UI", 28, "bold")
            ).pack()
