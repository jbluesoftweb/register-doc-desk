from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import ttk
from typing import TYPE_CHECKING

from registerdoc.domain.documento import ASUNTO_MAXIMO, INDICATIVO_MAXIMO, Documento
from registerdoc.ui.flujo import ir_a_documentos
from registerdoc.ui.formulario import agregar_campo, agregar_lista, agregar_texto_largo
from registerdoc.ui.pantalla import Pantalla
from registerdoc.ui.presentacion_documentos import normalizar_asunto, parsear_fecha

if TYPE_CHECKING:
    from registerdoc.services.autenticacion import SesionUsuario
    from registerdoc.ui.aplicacion import Aplicacion

AYUDA_FECHA = "Formato dd/mm/aaaa. No puede ser posterior a hoy."
AYUDA_FOLIO = "Opcional."
TITULO_REGISTRO = "Registrar documento"
TEXTO_GUARDAR = "Guardar"


class PantallaRegistroDocumento(Pantalla):
    """Formulario para registrar un documento nuevo.

    Tras guardar se queda en el formulario, con el tipo y la fecha conservados, para registrar
    varios documentos seguidos; un aviso verde confirma cual se registro.

    La pantalla de edicion hereda de esta y cambia solo lo que se marca como "gancho": el
    titulo, el texto del boton, los tipos que se ofrecen, que se hace al guardar y que pasa
    despues.
    """

    titulo = TITULO_REGISTRO
    texto_boton = TEXTO_GUARDAR

    def __init__(self, padre: ttk.Frame, app: Aplicacion) -> None:
        super().__init__(padre, app)
        self._ids_por_tipo: dict[str, int] = {}
        self._tipo = tk.StringVar()
        self._indicativo = tk.StringVar()
        self._fecha = tk.StringVar(value=date.today().strftime("%d/%m/%Y"))
        self._folio = tk.StringVar()
        self._confirmacion = tk.StringVar()

        cabecera = ttk.Frame(self)
        cabecera.pack(fill="x")
        ttk.Label(cabecera, text=self.titulo, font=("Segoe UI", 18, "bold")).pack(side="left")
        ttk.Button(
            cabecera, text="Volver a la lista", command=lambda: ir_a_documentos(self.app)
        ).pack(side="right")

        formulario = ttk.Frame(self)
        formulario.pack(pady=(24, 0))
        self._lista_tipo = agregar_lista(formulario, 0, "Tipo", self._tipo)
        self._entrada_indicativo = agregar_campo(
            formulario,
            2,
            "Indicativo",
            self._indicativo,
            f"Por ejemplo OF-001-2026 (hasta {INDICATIVO_MAXIMO} caracteres).",
        )
        self._entrada_fecha = agregar_campo(formulario, 4, "Fecha", self._fecha, AYUDA_FECHA)
        self._texto_asunto = agregar_texto_largo(
            formulario, 6, "Asunto", ayuda=f"Hasta {ASUNTO_MAXIMO} caracteres."
        )
        self._entrada_folio = agregar_campo(formulario, 8, "Folio", self._folio, AYUDA_FOLIO)
        self._entrada_indicativo.bind("<Return>", lambda _evento: self._guardar())
        self._entrada_fecha.bind("<Return>", lambda _evento: self._guardar())
        self._entrada_folio.bind("<Return>", lambda _evento: self._guardar())

        ttk.Button(self, text=self.texto_boton, command=self._guardar).pack(pady=(20, 8))
        ttk.Label(self, textvariable=self._confirmacion, foreground="green4").pack()

        self._cargar_tipos()
        self._entrada_indicativo.focus_set()

    def _cargar_tipos(self) -> None:
        contexto = self.app.contexto
        sesion = contexto.exigir_sesion()
        tipos = self.intentar(lambda: self._tipos_ofrecidos(sesion)).valor
        self._ids_por_tipo = tipos or {}
        self._lista_tipo.configure(values=list(self._ids_por_tipo))

    def _tipos_ofrecidos(self, sesion: SesionUsuario) -> dict[str, int]:
        """Gancho: los tipos que se pueden elegir, como {nombre: id}."""
        # Solo los tipos activos: a un tipo desactivado ya no se le registran documentos.
        tipos = self.app.contexto.tipos_doc.listar(sesion, solo_activos=True)
        return {tipo.nombre: tipo.id for tipo in tipos if tipo.id is not None}

    def _guardar(self) -> None:
        self._confirmacion.set("")
        sesion = self.app.contexto.exigir_sesion()
        resultado = self.intentar(lambda: self._leer_y_enviar(sesion))
        if not resultado.ok or resultado.valor is None:
            return  # los datos escritos se conservan para corregirlos
        self._al_guardar(resultado.valor)

    def _leer_y_enviar(self, sesion: SesionUsuario) -> Documento:
        tipo_id = self._ids_por_tipo.get(self._tipo.get())
        if tipo_id is None:
            raise ValueError("Seleccione el tipo de documento.")
        fecha = parsear_fecha(self._fecha.get())
        asunto = normalizar_asunto(self._texto_asunto.get("1.0", "end-1c"))
        return self._enviar(
            sesion, tipo_id, self._indicativo.get(), fecha, asunto, self._folio.get()
        )

    def _enviar(
        self,
        sesion: SesionUsuario,
        tipo_id: int,
        indicativo: str,
        fecha: date,
        asunto: str,
        folio: str,
    ) -> Documento:
        """Gancho: que se hace con los datos ya revisados (aqui, registrar uno nuevo)."""
        return self.app.contexto.documentos.registrar(
            sesion, tipo_id, indicativo, fecha, asunto, folio
        )

    def _al_guardar(self, documento: Documento) -> None:
        """Gancho: que pasa tras guardar bien (aqui, avisar y dejar listo el siguiente)."""
        self._confirmacion.set(
            f"Registrado: {documento.indicativo} ({self._tipo.get()}, "
            f"{documento.fecha_doc.strftime('%d/%m/%Y')})."
        )
        self._indicativo.set("")
        self._folio.set("")
        self._texto_asunto.delete("1.0", "end")
        self._entrada_indicativo.focus_set()
