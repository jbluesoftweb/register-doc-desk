import sqlite3
from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime

from registerdoc.domain.documento import Documento
from registerdoc.domain.permisos import Permiso
from registerdoc.repositories.documento_repositorio import (
    TAMANO_PAGINA_POR_DEFECTO,
    DocumentoRepositorio,
    FiltroDocumentos,
    PaginaDocumentos,
    ResumenDocumentos,
)
from registerdoc.repositories.errores import RegistroNoEncontradoError
from registerdoc.repositories.tipo_doc_repositorio import TipoDocRepositorio
from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.services.autorizacion import Autorizador


class ServicioDocumentos:
    """Registro, busqueda, edicion y anulacion de documentos.

    Permisos: todos los roles registran y consultan; editar y anular (o des-anular)
    es de ADMIN y SISTEMAS. Los documentos nunca se eliminan: solo se anulan, y los
    anulados siguen apareciendo en las busquedas. Este servicio controla la transaccion.
    """

    def __init__(
        self,
        conexion: sqlite3.Connection,
        reloj: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._conexion = conexion
        self._autorizador = Autorizador(conexion)
        self._documentos = DocumentoRepositorio(conexion)
        self._tipos = TipoDocRepositorio(conexion)
        self._reloj = reloj

    def registrar(
        self,
        sesion: SesionUsuario,
        tipo_doc_id: int,
        indicativo: str,
        fecha_doc: date,
        asunto: str,
        folio: str = "",
    ) -> Documento:
        usuario = self._autorizador.exigir(sesion, Permiso.DOCUMENTO_REGISTRAR)
        ahora = self._reloj()
        documento = Documento(  # la propia entidad valida los datos
            tipo_doc_id=tipo_doc_id,
            indicativo=indicativo,
            fecha_doc=fecha_doc,
            asunto=asunto,
            folio=folio,
            creado_por=usuario.id,
            creado_en=ahora,
        )
        documento.validar_fecha_no_futura(ahora.date())
        self._exigir_tipo_activo(tipo_doc_id)
        with self._conexion:
            return self._documentos.crear(documento)

    def buscar(
        self,
        sesion: SesionUsuario,
        filtro: FiltroDocumentos | None = None,
        pagina: int = 1,
        tamano: int = TAMANO_PAGINA_POR_DEFECTO,
    ) -> PaginaDocumentos:
        self._autorizador.exigir(sesion, Permiso.DOCUMENTO_CONSULTAR)
        return self._documentos.buscar(filtro, pagina, tamano)

    def anios(self, sesion: SesionUsuario) -> list[int]:
        """Anios con documentos, para el filtro de la lista (del mas reciente al mas antiguo)."""
        self._autorizador.exigir(sesion, Permiso.DOCUMENTO_CONSULTAR)
        return self._documentos.anios()

    def resumen(self, sesion: SesionUsuario) -> ResumenDocumentos:
        """Contadores para la pantalla de inicio; "del anio" es el anio de hoy segun el reloj."""
        self._autorizador.exigir(sesion, Permiso.DOCUMENTO_CONSULTAR)
        return self._documentos.resumir(self._reloj().year)

    def obtener(self, sesion: SesionUsuario, documento_id: int) -> Documento:
        self._autorizador.exigir(sesion, Permiso.DOCUMENTO_CONSULTAR)
        return self._leer(documento_id)

    def editar(
        self,
        sesion: SesionUsuario,
        documento_id: int,
        tipo_doc_id: int,
        indicativo: str,
        fecha_doc: date,
        asunto: str,
        folio: str = "",
    ) -> Documento:
        usuario = self._autorizador.exigir(sesion, Permiso.DOCUMENTO_EDITAR)
        ahora = self._reloj()
        actual = self._leer(documento_id)
        if actual.anulado:
            raise ValueError(
                "Un documento anulado no se puede editar: primero hay que des-anularlo"
            )
        # replace() crea un Documento nuevo, y asi se vuelven a validar todos los datos.
        nuevo = replace(
            actual,
            tipo_doc_id=tipo_doc_id,
            indicativo=indicativo,
            fecha_doc=fecha_doc,
            asunto=asunto,
            folio=folio,
            modificado_por=usuario.id,
            modificado_en=ahora,
        )
        nuevo.validar_fecha_no_futura(ahora.date())
        if nuevo.tipo_doc_id != actual.tipo_doc_id:
            # Un documento puede conservar un tipo ya desactivado, pero no pasarse a uno asi.
            self._exigir_tipo_activo(nuevo.tipo_doc_id)
        with self._conexion:
            self._documentos.actualizar_datos(nuevo)
        return nuevo

    def anular(self, sesion: SesionUsuario, documento_id: int, motivo: str) -> Documento:
        usuario = self._autorizador.exigir(sesion, Permiso.DOCUMENTO_ANULAR)
        documento = self._leer(documento_id)
        documento.anular(usuario.id, motivo, self._reloj())
        with self._conexion:
            self._documentos.actualizar_anulacion(documento)
        return documento

    def des_anular(self, sesion: SesionUsuario, documento_id: int) -> Documento:
        usuario = self._autorizador.exigir(sesion, Permiso.DOCUMENTO_ANULAR)
        documento = self._leer(documento_id)
        documento.des_anular(usuario.id, self._reloj())
        with self._conexion:
            self._documentos.actualizar_anulacion(documento)
        return documento

    def _leer(self, documento_id: int) -> Documento:
        documento = self._documentos.obtener_por_id(documento_id)
        if documento is None:
            raise RegistroNoEncontradoError(f"No existe el documento con id {documento_id}.")
        return documento

    def _exigir_tipo_activo(self, tipo_doc_id: int) -> None:
        tipo = self._tipos.obtener_por_id(tipo_doc_id)
        if tipo is None or not tipo.activo:
            raise ValueError("El tipo de documento no esta disponible")
