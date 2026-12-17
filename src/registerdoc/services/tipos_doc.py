import sqlite3

from registerdoc.domain.permisos import Permiso
from registerdoc.domain.tipo_doc import TipoDoc
from registerdoc.repositories.errores import RegistroNoEncontradoError
from registerdoc.repositories.tipo_doc_repositorio import TipoDocRepositorio
from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.services.autorizacion import Autorizador
from registerdoc.services.errores import OperacionNoPermitidaError


class ServicioTiposDoc:
    """Catalogo de tipos de documento.

    Los tres roles pueden consultar, crear, renombrar, activar y desactivar.
    Nadie puede eliminar: un tipo desactivado deja de ofrecerse, pero los documentos
    que ya lo usan lo conservan. Este servicio controla la transaccion.
    """

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self._conexion = conexion
        self._autorizador = Autorizador(conexion)
        self._tipos = TipoDocRepositorio(conexion)

    def listar(self, sesion: SesionUsuario, solo_activos: bool = False) -> list[TipoDoc]:
        self._autorizador.exigir(sesion, Permiso.TIPO_DOC_CONSULTAR)
        return self._tipos.listar(solo_activos)

    def crear(self, sesion: SesionUsuario, nombre: str) -> TipoDoc:
        self._autorizador.exigir(sesion, Permiso.TIPO_DOC_GESTIONAR)
        nuevo = TipoDoc(nombre=nombre)  # valida el nombre
        with self._conexion:
            return self._tipos.crear(nuevo)

    def renombrar(self, sesion: SesionUsuario, tipo_id: int, nombre: str) -> TipoDoc:
        self._autorizador.exigir(sesion, Permiso.TIPO_DOC_GESTIONAR)
        actual = self._obtener(tipo_id)
        # Se crea un TipoDoc nuevo (y no se asigna el campo) para que se valide el nombre.
        cambiado = TipoDoc(nombre=nombre, activo=actual.activo, id=actual.id)
        with self._conexion:
            self._tipos.actualizar(cambiado)
        return cambiado

    def establecer_activo(self, sesion: SesionUsuario, tipo_id: int, activo: bool) -> TipoDoc:
        """Activa o desactiva un tipo. Siempre debe quedar al menos un tipo activo.

        Reactivar nunca se bloquea. Al desactivar, la comprobacion se hace despues del
        UPDATE y dentro de la misma transaccion: si ya no queda ningun activo, el error
        deshace el cambio, aunque otra instancia de la app haya desactivado otro tipo al
        mismo tiempo.
        """
        self._autorizador.exigir(sesion, Permiso.TIPO_DOC_GESTIONAR)
        actual = self._obtener(tipo_id)
        cambiado = TipoDoc(nombre=actual.nombre, activo=activo, id=actual.id)
        with self._conexion:
            self._tipos.actualizar(cambiado)
            if actual.activo and not activo and not self._tipos.listar(solo_activos=True):
                raise OperacionNoPermitidaError("Debe quedar al menos un tipo de documento activo.")
        return cambiado

    def _obtener(self, tipo_id: int) -> TipoDoc:
        tipo = self._tipos.obtener_por_id(tipo_id)
        if tipo is None:
            raise RegistroNoEncontradoError(f"No existe el tipo con id {tipo_id}.")
        return tipo
