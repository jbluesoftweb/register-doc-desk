class AutenticacionError(Exception):
    """Base de los errores al iniciar sesion."""


class CredencialesInvalidasError(AutenticacionError):
    """Usuario o clave incorrectos. El mensaje es el mismo exista o no el usuario."""

    def __init__(self) -> None:
        super().__init__("Usuario o clave incorrectos.")


class CuentaBloqueadaError(AutenticacionError):
    """Demasiados intentos fallidos: la cuenta esta bloqueada de forma temporal."""

    def __init__(self, minutos_restantes: int) -> None:
        super().__init__(
            f"Demasiados intentos fallidos. Intente de nuevo en {minutos_restantes} minuto(s)."
        )
        self.minutos_restantes = minutos_restantes


class SesionInvalidaError(AutenticacionError):
    """La sesion ya no corresponde a un usuario activo (por ejemplo, lo desactivaron)."""

    def __init__(self) -> None:
        super().__init__("La sesion ya no es valida. Vuelva a iniciar sesion.")


class ClaveActualIncorrectaError(AutenticacionError):
    """La clave actual escrita al cambiar de clave no es correcta."""

    def __init__(self) -> None:
        super().__init__("La clave actual es incorrecta.")


class ConfiguracionYaRealizadaError(Exception):
    """Se intento hacer la configuracion inicial cuando ya existen usuarios."""

    def __init__(self) -> None:
        super().__init__("La configuracion inicial ya fue realizada.")


class AutorizacionError(Exception):
    """Base de los errores por falta de autorizacion."""


class PermisoDenegadoError(AutorizacionError):
    """El rol del usuario no permite la accion pedida."""

    def __init__(self) -> None:
        super().__init__("No tiene permiso para realizar esta accion.")


class ClaveTemporalPendienteError(AutorizacionError):
    """Debe cambiar su clave temporal antes de hacer cualquier otra cosa."""

    def __init__(self) -> None:
        super().__init__("Debe cambiar su clave antes de continuar.")


class OperacionNoPermitidaError(AutorizacionError):
    """La accion rompe una regla de proteccion (por ejemplo, desactivarse a si mismo)."""
