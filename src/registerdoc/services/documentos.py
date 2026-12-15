import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, replace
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
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.services.autorizacion import Autorizador


@dataclass(frozen=True)
class DetalleDocumento:
    """Un documento con los nombres que hacen falta para mostrarlo completo.

    Cada nombre es None si no se encontro (tipo o usuario inexistente, o no aplica: por
    ejemplo `anulado_por` en un documento vigente). Que texto mostrar lo decide la interfaz.
    """

    documento: Documento
    tipo_nombre: str | None
    registrado_por: str | None
    modificado_por: str | None
    anulado_por: str | None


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
        self._usuarios = UsuarioRepositorio(conexion)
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

    def detalle(self, sesion: SesionUsuario, documento_id: int) -> DetalleDocumento:
        """Todo lo que se muestra en "Ver documento". Solo lee: no modifica nada.

        Los nombres de quien registro, modifico o anulo se resuelven aqui, asi cualquier rol
        que pueda consultar los ve sin necesitar permiso para administrar usuarios.
        """
        self._autorizador.exigir(sesion, Permiso.DOCUMENTO_CONSULTAR)
        documento = self._leer(documento_id)
        tipo = self._tipos.obtener_por_id(documento.tipo_doc_id)
        ids = [
            usuario_id
            for usuario_id in (
                documento.creado_por,
                documento.modificado_por,
                documento.anulado_por,
            )
            if usuario_id is not None
        ]
        nombres = self._usuarios.nombres_por_ids(ids)

        def nombre(usuario_id: int | None) -> str | None:
            return None if usuario_id is None else nombres.get(usuario_id)

        return DetalleDocumento(
            documento=documento,
            tipo_nombre=None if tipo is None else tipo.nombre,
            registrado_por=nombre(documento.creado_por),
            modificado_por=nombre(documento.modificado_por),
            anulado_por=nombre(documento.anulado_por),
        )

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
