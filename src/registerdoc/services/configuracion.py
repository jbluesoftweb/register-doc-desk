import sqlite3
from collections.abc import Callable
from datetime import datetime

from registerdoc.domain.politica_clave import ClaveInvalidaError, validar_clave
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.security.hashing import PARAMETROS_ACTUALES, ParametrosScrypt, hashear_clave
from registerdoc.services.errores import ConfiguracionYaRealizadaError


class ServicioConfiguracion:
    """Asistente de configuracion inicial: crea al primer usuario SISTEMAS.

    No hay usuario ni clave de fabrica: quien instala elige los suyos. Solo funciona
    mientras no exista ningun usuario; despues, crear usuarios es tarea de SISTEMAS y ADMIN.
    """

    def __init__(
        self,
        conexion: sqlite3.Connection,
        reloj: Callable[[], datetime] = datetime.now,
        parametros_hash: ParametrosScrypt = PARAMETROS_ACTUALES,
    ) -> None:
        self._conexion = conexion
        self._usuarios = UsuarioRepositorio(conexion)
        self._reloj = reloj
        self._parametros = parametros_hash

    def requiere_configuracion_inicial(self) -> bool:
        return self._usuarios.contar() == 0

    def crear_primer_usuario(
        self, username: str, nombre_completo: str, clave: str, confirmacion: str
    ) -> None:
        """Crea el primer usuario, con rol SISTEMAS.

        Lanza ConfiguracionYaRealizadaError si ya existe algun usuario.
        """
        if not self.requiere_configuracion_inicial():
            raise ConfiguracionYaRealizadaError

        problemas = validar_clave(clave, username)
        if clave != confirmacion:
            problemas.append("La clave y su confirmacion no coinciden.")
        if problemas:
            raise ClaveInvalidaError(problemas)

        hasheada = hashear_clave(clave, self._parametros)
        # La propia entidad valida el usuario y el nombre (lanza ValueError si no sirven).
        # La clave la eligio esta misma persona, asi que no se le obliga a cambiarla.
        usuario = Usuario(
            username=username,
            nombre_completo=nombre_completo,
            rol=Rol.SISTEMAS,
            password_hash=hasheada.password_hash,
            password_salt=hasheada.password_salt,
            activo=True,
            debe_cambiar_clave=False,
        )
        with self._conexion:
            # Se vuelve a comprobar dentro de la transaccion, justo antes de guardar.
            if not self.requiere_configuracion_inicial():
                raise ConfiguracionYaRealizadaError
            self._usuarios.crear(usuario)
