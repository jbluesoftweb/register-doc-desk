from __future__ import annotations

from datetime import date
from tkinter import ttk
from typing import TYPE_CHECKING

from registerdoc.domain.documento import Documento
from registerdoc.ui.flujo import ir_a_documentos
from registerdoc.ui.pantallas.registro_documento import PantallaRegistroDocumento
from registerdoc.ui.presentacion_documentos import tipos_para_editar

if TYPE_CHECKING:
    from registerdoc.services.autenticacion import SesionUsuario
    from registerdoc.ui.aplicacion import Aplicacion


class PantallaEdicionDocumento(PantallaRegistroDocumento):
    """El mismo formulario del registro, con los datos de un documento ya cargados.

    Al guardar vuelve a la lista. Quien la abre (la lista) ya comprobo que el documento no
    este anulado; el servicio lo vuelve a comprobar, igual que el permiso de editar.
    """

    titulo = "Editar documento"
    texto_boton = "Guardar cambios"

    def __init__(self, padre: ttk.Frame, app: Aplicacion, documento: Documento) -> None:
        # Hace falta antes de construir el formulario: la lista de tipos depende del documento.
        if documento.id is None:
            raise ValueError("Solo se puede editar un documento ya registrado.")
        self._documento = documento
        self._documento_id: int = documento.id
        super().__init__(padre, app)
        self._cargar_datos()

    def _cargar_datos(self) -> None:
        documento = self._documento
        nombre_tipo = next(
            (nombre for nombre, id_ in self._ids_por_tipo.items() if id_ == documento.tipo_doc_id),
            "",
        )
        self._tipo.set(nombre_tipo)
        self._indicativo.set(documento.indicativo)
        self._fecha.set(documento.fecha_doc.strftime("%d/%m/%Y"))
        self._texto_asunto.insert("1.0", documento.asunto)
        self._folio.set(documento.folio)

    def _tipos_ofrecidos(self, sesion: SesionUsuario) -> dict[str, int]:
        tipos = self.app.contexto.tipos_doc.listar(sesion)
        return tipos_para_editar(tipos, self._documento.tipo_doc_id)

    def _enviar(
        self,
        sesion: SesionUsuario,
        tipo_id: int,
        indicativo: str,
        fecha: date,
        asunto: str,
        folio: str,
    ) -> Documento:
        return self.app.contexto.documentos.editar(
            sesion, self._documento_id, tipo_id, indicativo, fecha, asunto, folio
        )

    def _al_guardar(self, documento: Documento) -> None:
        ir_a_documentos(self.app)
