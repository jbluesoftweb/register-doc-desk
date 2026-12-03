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
