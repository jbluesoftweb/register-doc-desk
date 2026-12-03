from dataclasses import dataclass

from registerdoc.domain.politica_clave import ClaveInvalidaError
from registerdoc.repositories.errores import RegistroDuplicadoError, RegistroNoEncontradoError
from registerdoc.services.errores import (
    AutenticacionError,
    AutorizacionError,
    ConfiguracionYaRealizadaError,
)

MENSAJE_INESPERADO = (
    "Ocurrió un error inesperado y la operación no se completó. "
    "Si se repite, avise al administrador del sistema."
)

# Errores que los servicios lanzan a proposito para avisar de algo a la persona
# (un dato mal escrito, falta de permiso, un duplicado...). Su mensaje es claro y seguro.
_ERRORES_ESPERADOS = (
    AutenticacionError,
    AutorizacionError,
    ConfiguracionYaRealizadaError,
    RegistroDuplicadoError,
    RegistroNoEncontradoError,
    ValueError,
)


@dataclass(frozen=True)
class MensajeError:
    texto: str
    inesperado: bool


def describir_error(error: BaseException) -> MensajeError:
    """Convierte un error en el texto que se le muestra a la persona.

    Los errores esperados muestran su propio mensaje. Cualquier otro (un fallo de la base
    de datos, un error de programacion...) muestra un aviso generico: los detalles tecnicos
    van al archivo de registro y nunca a la pantalla.
    """
    if isinstance(error, ClaveInvalidaError):
        lineas = "\n".join(f"• {problema}" for problema in error.problemas)
        return MensajeError(f"La clave no cumple las reglas:\n{lineas}", inesperado=False)
    if isinstance(error, _ERRORES_ESPERADOS):
        texto = str(error).strip()
        if texto:
            return MensajeError(texto, inesperado=False)
    return MensajeError(MENSAJE_INESPERADO, inesperado=True)
