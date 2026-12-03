from dataclasses import dataclass
from datetime import datetime
from enum import Enum

USERNAME_INTENTADO_MAXIMO = 100


class TipoEvento(Enum):
    """Eventos de acceso que se registran. Los valores coinciden con el CHECK de la base."""

    LOGIN_OK = "LOGIN_OK"
    LOGIN_FALLIDO = "LOGIN_FALLIDO"
    BLOQUEO = "BLOQUEO"
    LOGOUT = "LOGOUT"
    SESION_EXPIRADA = "SESION_EXPIRADA"
    CAMBIO_CLAVE = "CAMBIO_CLAVE"


@dataclass
class EventoAcceso:
    """Un renglon de la bitacora de accesos.

    Guarda el usuario que se intento (aunque no exista) pero jamas una contrasena.
    """

    evento: TipoEvento
    username_intentado: str
    fecha_hora: datetime
    usuario_id: int | None = None
    id: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.evento, TipoEvento):
            raise TypeError("El evento debe ser un valor de la enumeracion TipoEvento")
        if not isinstance(self.fecha_hora, datetime):
            raise TypeError("La fecha y hora del evento debe ser un datetime")
        # Se normaliza igual que Usuario.username para poder contar intentos por usuario.
        # Se recorta porque quien escribe el texto es, en un login fallido, un desconocido.
        normalizado = self.username_intentado.strip().lower()
        self.username_intentado = normalizado[:USERNAME_INTENTADO_MAXIMO]
