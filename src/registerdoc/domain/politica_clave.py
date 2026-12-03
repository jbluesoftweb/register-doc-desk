"""Reglas que debe cumplir una contrasena nueva (sin dependencias de base de datos ni pantalla).

Reglas acordadas: minimo 8 caracteres, maximo 128, distinta del nombre de usuario,
fuera de una lista corta de claves muy comunes y no vacia ni solo espacios.
No se exigen mayusculas ni simbolos: pesa mas la longitud y evitar claves previsibles.
"""

import unicodedata

CLAVE_MINIMA = 8
CLAVE_MAXIMA = 128

# Claves que cualquier intruso prueba primero. Se guardan en minusculas y sin tildes;
# la comparacion tambien ignora mayusculas y tildes. Todas tienen 8 caracteres o mas:
# las mas cortas ya las rechaza el minimo.
CLAVES_COMUNES = frozenset(
    {
        "12345678",
        "123456789",
        "1234567890",
        "11111111",
        "00000000",
        "87654321",
        "12341234",
        "123123123",
        "password",
        "password1",
        "password123",
        "contrasena",
        "contrasena1",
        "contrasena123",
        "qwertyui",
        "qwerty123",
        "qwertyuiop",
        "asdfghjk",
        "asdf1234",
        "abc12345",
        "iloveyou",
        "letmein1",
        "admin123",
        "administrador",
        "bienvenido",
        "bienvenido1",
        "sistemas",
        "sistemas1",
        "sistemas123",
        "registrador",
        "registerdoc",
        "jbluesoft",
    }
)


class ClaveInvalidaError(ValueError):
    """La clave no cumple las reglas. `problemas` lista todo lo que hay que corregir."""

    def __init__(self, problemas: list[str]) -> None:
        super().__init__("; ".join(problemas))
        self.problemas = problemas


def _para_comparar(texto: str) -> str:
    """Minusculas y sin tildes, para comparar sin que importen mayusculas ni acentos."""
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in descompuesto if not unicodedata.combining(c)).casefold()


def validar_clave(clave: str, username: str) -> list[str]:
    """Devuelve la lista de problemas de la clave. Lista vacia = la clave es aceptable."""
    if not isinstance(clave, str):
        raise TypeError("La clave debe ser un texto")

    if clave.strip() == "":
        return ["La clave no puede estar vacia ni ser solo espacios."]

    problemas: list[str] = []
    largo = len(unicodedata.normalize("NFKC", clave))
    if largo < CLAVE_MINIMA:
        problemas.append(f"La clave debe tener al menos {CLAVE_MINIMA} caracteres.")
    if largo > CLAVE_MAXIMA:
        problemas.append(f"La clave no puede superar {CLAVE_MAXIMA} caracteres.")

    comparable = _para_comparar(clave)
    if comparable == _para_comparar(username.strip()):
        problemas.append("La clave no puede ser igual al nombre de usuario.")
    if comparable in CLAVES_COMUNES:
        problemas.append("La clave es demasiado comun; elija otra menos previsible.")
    return problemas


def exigir_clave_valida(clave: str, username: str) -> None:
    """Lanza ClaveInvalidaError si la clave no cumple las reglas."""
    problemas = validar_clave(clave, username)
    if problemas:
        raise ClaveInvalidaError(problemas)
