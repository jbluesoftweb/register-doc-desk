import math
import sqlite3
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from registerdoc.domain.evento_acceso import USERNAME_INTENTADO_MAXIMO, EventoAcceso, TipoEvento
from registerdoc.domain.politica_clave import CLAVE_MAXIMA, ClaveInvalidaError, validar_clave
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.bitacora_repositorio import BitacoraRepositorio
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.security.hashing import (
    PARAMETROS_ACTUALES,
    ClaveHasheada,
    ParametrosScrypt,
    hashear_clave,
    necesita_nuevo_hash,
    verificar_clave,
)
from registerdoc.services.errores import (
    ClaveActualIncorrectaError,
    CredencialesInvalidasError,
    CuentaBloqueadaError,
    SesionInvalidaError,
)

INTENTOS_MAXIMOS = 5
VENTANA_INTENTOS = timedelta(minutes=15)
DURACION_BLOQUEO = timedelta(minutes=15)

# Un ingreso correcto o un cambio de clave (por ejemplo, un reinicio hecho por un
# administrador) dejan la cuenta "a cero": los fallos anteriores ya no cuentan.
EVENTOS_QUE_REINICIAN = frozenset({TipoEvento.LOGIN_OK, TipoEvento.CAMBIO_CLAVE})


@dataclass(frozen=True)
class SesionUsuario:
    """Lo que el resto de la aplicacion necesita saber de quien inicio sesion.

    No incluye el hash ni la sal de la clave.
    """

    usuario_id: int
    username: str
    nombre_completo: str
    rol: Rol
    debe_cambiar_clave: bool


def _normalizar_username(username: str) -> str:
    # Misma normalizacion que Usuario y EventoAcceso, para que los intentos se cuenten bien.
    return username.strip().lower()[:USERNAME_INTENTADO_MAXIMO]


def _misma_clave(una: str, otra: str) -> bool:
    return unicodedata.normalize("NFKC", una) == unicodedata.normalize("NFKC", otra)


def _id_de(usuario: Usuario) -> int:
    if usuario.id is None:
        raise ValueError("El usuario leido de la base no tiene id.")
    return usuario.id


def _minutos_restantes(hasta: datetime, ahora: datetime) -> int:
    return max(1, math.ceil((hasta - ahora).total_seconds() / 60))


class ServicioAutenticacion:
    """Inicio y cierre de sesion, con bloqueo por intentos fallidos y bitacora de accesos.

    Este servicio controla la transaccion: cada operacion guarda (commit) todo junto o nada.
    """

    def __init__(
        self,
        conexion: sqlite3.Connection,
        reloj: Callable[[], datetime] = datetime.now,
        parametros_hash: ParametrosScrypt = PARAMETROS_ACTUALES,
    ) -> None:
        self._conexion = conexion
        self._usuarios = UsuarioRepositorio(conexion)
        self._bitacora = BitacoraRepositorio(conexion)
        self._reloj = reloj
        self._parametros = parametros_hash
        self._clave_ficticia: ClaveHasheada | None = None

    def iniciar_sesion(self, username: str, clave: str) -> SesionUsuario:
        ahora = self._reloj()
        nombre = _normalizar_username(username)

        hasta = self._bloqueado_hasta(nombre, ahora)
        if hasta is not None:
            # Con la cuenta bloqueada ni se revisa la clave ni se registra el intento:
            # asi un atacante no puede alargar el bloqueo de otra persona.
            raise CuentaBloqueadaError(_minutos_restantes(hasta, ahora))

        usuario = self._usuarios.obtener_por_username(nombre)
        clave_correcta = self._clave_correcta(usuario, clave)

        sesion: SesionUsuario | None = None
        hasta = None
        # `with conexion` guarda (commit) al terminar bien y deshace (rollback) si hay un error.
        # Los errores de autenticacion se lanzan despues, ya fuera del bloque, para que
        # el registro del intento fallido SI se guarde.
        with self._conexion:
            if usuario is not None and usuario.activo and clave_correcta:
                sesion = self._aceptar(usuario, clave, nombre, ahora)
            else:
                hasta = self._registrar_fallo(usuario, nombre, ahora)

        if sesion is not None:
            return sesion
        if hasta is not None:
            raise CuentaBloqueadaError(_minutos_restantes(hasta, ahora))
        raise CredencialesInvalidasError

    def cambiar_clave(
        self, sesion: SesionUsuario, clave_actual: str, clave_nueva: str
    ) -> SesionUsuario:
        """Cambia la clave de quien tiene la sesion abierta y devuelve la sesion actualizada.

        Pide la clave actual de nuevo. Si es incorrecta cuenta como intento fallido (igual que
        en el inicio de sesion), para que una sesion abierta y desatendida no sirva para
        adivinar la clave. La clave nueva debe cumplir las reglas y ser distinta de la actual.
        """
        ahora = self._reloj()
        hasta = self._bloqueado_hasta(sesion.username, ahora)
        if hasta is not None:
            raise CuentaBloqueadaError(_minutos_restantes(hasta, ahora))

        usuario = self._usuarios.obtener_por_id(sesion.usuario_id)
        if usuario is None or not usuario.activo:
            raise SesionInvalidaError

        if not self._clave_correcta(usuario, clave_actual):
            with self._conexion:
                hasta = self._registrar_fallo(usuario, usuario.username, ahora)
            if hasta is not None:
                raise CuentaBloqueadaError(_minutos_restantes(hasta, ahora))
            raise ClaveActualIncorrectaError

        problemas = validar_clave(clave_nueva, usuario.username)
        if _misma_clave(clave_actual, clave_nueva):
            problemas.append("La clave nueva debe ser distinta de la actual.")
        if problemas:
            raise ClaveInvalidaError(problemas)

        nuevo = hashear_clave(clave_nueva, self._parametros)
        with self._conexion:
            self._usuarios.cambiar_clave(
                _id_de(usuario), nuevo.password_hash, nuevo.password_salt, debe_cambiar_clave=False
            )
            self._registrar(TipoEvento.CAMBIO_CLAVE, usuario.username, ahora, usuario)
        return replace(sesion, debe_cambiar_clave=False)

    def cerrar_sesion(self, sesion: SesionUsuario, expirada: bool = False) -> None:
        """Registra el cierre de sesion (LOGOUT) o su expiracion por inactividad."""
        tipo = TipoEvento.SESION_EXPIRADA if expirada else TipoEvento.LOGOUT
        with self._conexion:
            self._bitacora.registrar(
                EventoAcceso(tipo, sesion.username, self._reloj(), usuario_id=sesion.usuario_id)
            )

    def _clave_correcta(self, usuario: Usuario | None, clave: str) -> bool:
        if not isinstance(clave, str):
            return False
        if len(unicodedata.normalize("NFKC", clave)) > CLAVE_MAXIMA:
            return False  # ninguna clave valida es tan larga: no se gasta tiempo en calcularla
        if usuario is None:
            # El usuario no existe: se hace igual un calculo de hash para que responder
            # tarde lo mismo y no se pueda adivinar que usuarios existen midiendo el tiempo.
            ficticia = self._obtener_clave_ficticia()
            verificar_clave(clave, ficticia.password_hash, ficticia.password_salt)
            return False
        return verificar_clave(clave, usuario.password_hash, usuario.password_salt)

    def _obtener_clave_ficticia(self) -> ClaveHasheada:
        if self._clave_ficticia is None:
            self._clave_ficticia = hashear_clave("clave-ficticia", self._parametros)
        return self._clave_ficticia

    def _aceptar(self, usuario: Usuario, clave: str, nombre: str, ahora: datetime) -> SesionUsuario:
        usuario_id = _id_de(usuario)
        if necesita_nuevo_hash(usuario.password_hash, self._parametros):
            nuevo = hashear_clave(clave, self._parametros)
            self._usuarios.cambiar_clave(
                usuario_id, nuevo.password_hash, nuevo.password_salt, usuario.debe_cambiar_clave
            )
        self._registrar(TipoEvento.LOGIN_OK, nombre, ahora, usuario)
        return SesionUsuario(
            usuario_id=usuario_id,
            username=usuario.username,
            nombre_completo=usuario.nombre_completo,
            rol=usuario.rol,
            debe_cambiar_clave=usuario.debe_cambiar_clave,
        )

    def _registrar_fallo(
        self, usuario: Usuario | None, nombre: str, ahora: datetime
    ) -> datetime | None:
        """Registra un intento fallido. Si con este se activa el bloqueo, lo registra tambien.

        Devuelve hasta cuando queda bloqueado el usuario, o None si no se activo el bloqueo.
        """
        self._registrar(TipoEvento.LOGIN_FALLIDO, nombre, ahora, usuario)
        hasta = self._bloqueado_hasta(nombre, ahora)
        if hasta is not None:
            self._registrar(TipoEvento.BLOQUEO, nombre, ahora, usuario)
        return hasta

    def _registrar(
        self, tipo: TipoEvento, nombre: str, ahora: datetime, usuario: Usuario | None
    ) -> None:
        usuario_id = None if usuario is None else usuario.id
        self._bitacora.registrar(EventoAcceso(tipo, nombre, ahora, usuario_id=usuario_id))

    def _bloqueado_hasta(self, nombre: str, ahora: datetime) -> datetime | None:
        """Hasta cuando esta bloqueado un usuario, o None si no lo esta.

        Bloqueado = sus ultimos 5 fallos (desde su ultimo ingreso correcto o cambio de clave)
        ocurrieron dentro de una ventana de 15 minutos, y no pasaron aun 15 minutos desde el
        ultimo. Se calcula solo con la bitacora; sirve igual para usuarios que no existen.
        """
        reinicio = self._bitacora.ultimo_evento(nombre, EVENTOS_QUE_REINICIAN)
        despues_del_evento = None if reinicio is None else reinicio.id
        fallos = self._bitacora.ultimos_fallidos(nombre, INTENTOS_MAXIMOS, despues_del_evento)
        if len(fallos) < INTENTOS_MAXIMOS:
            return None
        if fallos[0] - fallos[-1] > VENTANA_INTENTOS:
            return None
        hasta = fallos[0] + DURACION_BLOQUEO
        return hasta if ahora < hasta else None
