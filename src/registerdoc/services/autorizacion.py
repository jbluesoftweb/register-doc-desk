import sqlite3

from registerdoc.domain.permisos import Permiso, rol_tiene_permiso
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.services.errores import (
    ClaveTemporalPendienteError,
    PermisoDenegadoError,
    SesionInvalidaError,
)


class Autorizador:
    """Decide si quien tiene una sesion abierta puede hacer una accion.

    No se fia de lo que dice la sesion: vuelve a leer al usuario en la base, asi que un
    cambio de rol, una desactivacion o una clave temporal pendiente se notan en la
    siguiente accion, aunque la sesion siga abierta.
    """

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self._usuarios = UsuarioRepositorio(conexion)

    def exigir(self, sesion: SesionUsuario, permiso: Permiso) -> Usuario:
        """Devuelve al usuario actual (leido de la base) si puede hacer la accion.

        Lanza SesionInvalidaError, ClaveTemporalPendienteError o PermisoDenegadoError.
        """
        usuario = self._usuarios.obtener_por_id(sesion.usuario_id)
        if usuario is None or not usuario.activo:
            raise SesionInvalidaError
        if usuario.debe_cambiar_clave:
            raise ClaveTemporalPendienteError
        if not rol_tiene_permiso(usuario.rol, permiso):
            raise PermisoDenegadoError
        return usuario
