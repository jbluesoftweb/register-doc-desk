import secrets
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime

from registerdoc.domain.evento_acceso import EventoAcceso, TipoEvento
from registerdoc.domain.permisos import Permiso
from registerdoc.domain.politica_clave import validar_clave
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.bitacora_repositorio import BitacoraRepositorio
from registerdoc.repositories.errores import RegistroNoEncontradoError
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.security.hashing import PARAMETROS_ACTUALES, ParametrosScrypt, hashear_clave
from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.services.autorizacion import Autorizador
from registerdoc.services.errores import OperacionNoPermitidaError, PermisoDenegadoError

CLAVE_TEMPORAL_LONGITUD = 12
# Sin caracteres que se confunden al leerlos: I, O, l, 0 y 1.
_ALFABETO_CLAVE_TEMPORAL = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"


@dataclass(frozen=True)
class UsuarioResumen:
    """Lo que las pantallas pueden ver de un usuario. No incluye el hash ni la sal."""

    id: int
    username: str
    nombre_completo: str
    rol: Rol
    activo: bool
    debe_cambiar_clave: bool


@dataclass(frozen=True)
class CredencialTemporal:
    """Resultado de crear un usuario o reiniciar su clave.

    La clave temporal solo existe aqui: no se guarda en claro en ningun lado, asi que
    hay que mostrarla una sola vez. No aparece en el repr, para que no llegue a logs.
    """

    usuario: UsuarioResumen
    clave_temporal: str = field(repr=False)


def _generar_clave_temporal(username: str) -> str:
    while True:
        clave = "".join(
            secrets.choice(_ALFABETO_CLAVE_TEMPORAL) for _ in range(CLAVE_TEMPORAL_LONGITUD)
        )
        if not validar_clave(clave, username):  # cumple las mismas reglas que cualquier clave
            return clave


def _id_de(usuario: Usuario) -> int:
    if usuario.id is None:
        raise ValueError("El usuario leido de la base no tiene id.")
    return usuario.id


def _resumen(usuario: Usuario) -> UsuarioResumen:
    return UsuarioResumen(
        id=_id_de(usuario),
        username=usuario.username,
        nombre_completo=usuario.nombre_completo,
        rol=usuario.rol,
        activo=usuario.activo,
        debe_cambiar_clave=usuario.debe_cambiar_clave,
    )


class ServicioUsuarios:
    """Administracion de usuarios.

    SISTEMAS administra a todos los roles; ADMIN solo a REGISTRADOR (la regla vive en
    Usuario.puede_gestionar). Nadie se desactiva, se cambia el rol ni se reinicia la
    clave a si mismo: la propia clave se cambia con ServicioAutenticacion.cambiar_clave.
    Como solo un SISTEMAS activo puede tocar a otro SISTEMAS y nunca a si mismo, siempre
    queda al menos uno activo. Nadie elimina usuarios. Controla la transaccion.
    """

    def __init__(
        self,
        conexion: sqlite3.Connection,
        reloj: Callable[[], datetime] = datetime.now,
        parametros_hash: ParametrosScrypt = PARAMETROS_ACTUALES,
    ) -> None:
        self._conexion = conexion
        self._autorizador = Autorizador(conexion)
        self._usuarios = UsuarioRepositorio(conexion)
        self._bitacora = BitacoraRepositorio(conexion)
        self._reloj = reloj
        self._parametros = parametros_hash

    def listar(self, sesion: SesionUsuario) -> list[UsuarioResumen]:
        actor = self._autorizador.exigir(sesion, Permiso.USUARIO_GESTIONAR)
        visibles = [rol for rol in Rol if actor.puede_gestionar(rol)]
        return [_resumen(usuario) for usuario in self._usuarios.listar(visibles)]

    def obtener(self, sesion: SesionUsuario, usuario_id: int) -> UsuarioResumen:
        actor = self._autorizador.exigir(sesion, Permiso.USUARIO_GESTIONAR)
        return _resumen(self._gestionable(actor, usuario_id))

    def crear(
        self, sesion: SesionUsuario, username: str, nombre_completo: str, rol: Rol
    ) -> CredencialTemporal:
        actor = self._autorizador.exigir(sesion, Permiso.USUARIO_GESTIONAR)
        if not isinstance(rol, Rol):
            raise TypeError("El rol debe ser un valor de la enumeracion Rol")
        if not actor.puede_gestionar(rol):
            raise PermisoDenegadoError
        # El usuario se normaliza dentro de Usuario; la clave se genera con el nombre ya limpio.
        nombre_usuario = username.strip().lower()
        temporal = _generar_clave_temporal(nombre_usuario)
        hasheada = hashear_clave(temporal, self._parametros)
        nuevo = Usuario(  # la propia entidad valida usuario y nombre
            username=username,
            nombre_completo=nombre_completo,
            rol=rol,
            password_hash=hasheada.password_hash,
            password_salt=hasheada.password_salt,
            activo=True,
            debe_cambiar_clave=True,
        )
        with self._conexion:
            creado = self._usuarios.crear(nuevo)
        return CredencialTemporal(_resumen(creado), temporal)

    def editar(
        self, sesion: SesionUsuario, usuario_id: int, nombre_completo: str, rol: Rol
    ) -> UsuarioResumen:
        actor = self._autorizador.exigir(sesion, Permiso.USUARIO_GESTIONAR)
        if not isinstance(rol, Rol):
            raise TypeError("El rol debe ser un valor de la enumeracion Rol")
        objetivo = self._gestionable(actor, usuario_id)
        if rol is not objetivo.rol:
            if _id_de(objetivo) == _id_de(actor):
                raise OperacionNoPermitidaError("No puede cambiarse el rol a si mismo.")
            if not actor.puede_gestionar(rol):
                raise PermisoDenegadoError
        cambiado = replace(objetivo, nombre_completo=nombre_completo, rol=rol)  # valida
        with self._conexion:
            self._usuarios.actualizar_perfil(cambiado)
        return _resumen(cambiado)

    def restablecer_clave(self, sesion: SesionUsuario, usuario_id: int) -> CredencialTemporal:
        """Genera una clave temporal nueva. Quien la recibe debera cambiarla al ingresar.

        Tambien limpia el bloqueo por intentos fallidos (el CAMBIO_CLAVE reinicia la cuenta).
        """
        actor = self._autorizador.exigir(sesion, Permiso.USUARIO_GESTIONAR)
        objetivo = self._gestionable(actor, usuario_id)
        if _id_de(objetivo) == _id_de(actor):
            raise OperacionNoPermitidaError(
                "Su propia clave se cambia desde la opcion 'Cambiar mi clave'."
            )
        temporal = _generar_clave_temporal(objetivo.username)
        hasheada = hashear_clave(temporal, self._parametros)
        with self._conexion:
            self._usuarios.cambiar_clave(
                _id_de(objetivo),
                hasheada.password_hash,
                hasheada.password_salt,
                debe_cambiar_clave=True,
            )
            self._bitacora.registrar(
                EventoAcceso(
                    TipoEvento.CAMBIO_CLAVE,
                    objetivo.username,
                    self._reloj(),
                    usuario_id=_id_de(objetivo),
                )
            )
        return CredencialTemporal(_resumen(replace(objetivo, debe_cambiar_clave=True)), temporal)

    def establecer_activo(
        self, sesion: SesionUsuario, usuario_id: int, activo: bool
    ) -> UsuarioResumen:
        actor = self._autorizador.exigir(sesion, Permiso.USUARIO_GESTIONAR)
        objetivo = self._gestionable(actor, usuario_id)
        if not activo and _id_de(objetivo) == _id_de(actor):
            raise OperacionNoPermitidaError("No puede desactivarse a si mismo.")
        cambiado = replace(objetivo, activo=activo)
        with self._conexion:
            self._usuarios.actualizar_perfil(cambiado)
        return _resumen(cambiado)

    def _gestionable(self, actor: Usuario, usuario_id: int) -> Usuario:
        """Lee al usuario y comprueba que el actor tenga permiso sobre su rol."""
        objetivo = self._usuarios.obtener_por_id(usuario_id)
        if objetivo is None:
            raise RegistroNoEncontradoError(f"No existe el usuario con id {usuario_id}.")
        if not actor.puede_gestionar(objetivo.rol):
            raise PermisoDenegadoError
        return objetivo
