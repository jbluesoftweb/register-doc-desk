"""Hash de contrasenas con scrypt (biblioteca estandar de Python, sin dependencias).

Formato del hash guardado:  scrypt$<n_exp>$<r>$<p>$<hash en hexadecimal>
La sal se guarda aparte (columna password_salt), tambien en hexadecimal.
Los parametros viajan dentro del hash: se pueden subir en el futuro y las claves
antiguas siguen validando con los parametros con que se crearon.
"""

import hashlib
import hmac
import secrets
import unicodedata
from dataclasses import dataclass, field

ALGORITMO = "scrypt"
LONGITUD_HASH = 32
LONGITUD_SAL = 16

# Limites para los parametros leidos de la base: si alguien altera un hash guardado
# con valores enormes, se rechaza sin calcular (evita agotar la memoria del equipo).
N_EXP_MINIMO, N_EXP_MAXIMO = 2, 18
R_MAXIMO = 8
P_MAXIMO = 4


@dataclass(frozen=True)
class ParametrosScrypt:
    n_exp: int = 17  # N = 2 ** n_exp  (131072)
    r: int = 8
    p: int = 1


PARAMETROS_ACTUALES = ParametrosScrypt()


@dataclass(frozen=True)
class ClaveHasheada:
    password_hash: str = field(repr=False)
    password_salt: str = field(repr=False)


def _normalizar(clave: str) -> bytes:
    # NFKC: la misma clave escrita con letras compuestas o descompuestas da el mismo hash.
    return unicodedata.normalize("NFKC", clave).encode("utf-8")


def _calcular(clave: str, sal: bytes, parametros: ParametrosScrypt) -> bytes:
    n = 2**parametros.n_exp
    return hashlib.scrypt(
        _normalizar(clave),
        salt=sal,
        n=n,
        r=parametros.r,
        p=parametros.p,
        maxmem=256 * n * parametros.r,
        dklen=LONGITUD_HASH,
    )


def _leer_parametros(password_hash: str) -> tuple[ParametrosScrypt, bytes] | None:
    """Devuelve (parametros, hash en bytes) o None si el texto no es un hash valido."""
    partes = password_hash.split("$")
    if len(partes) != 5 or partes[0] != ALGORITMO:
        return None
    try:
        parametros = ParametrosScrypt(int(partes[1]), int(partes[2]), int(partes[3]))
        esperado = bytes.fromhex(partes[4])
    except ValueError:
        return None
    if not (
        N_EXP_MINIMO <= parametros.n_exp <= N_EXP_MAXIMO
        and 1 <= parametros.r <= R_MAXIMO
        and 1 <= parametros.p <= P_MAXIMO
        and len(esperado) == LONGITUD_HASH
    ):
        return None
    return parametros, esperado


def hashear_clave(clave: str, parametros: ParametrosScrypt = PARAMETROS_ACTUALES) -> ClaveHasheada:
    """Crea el hash y la sal de una clave. La sal es nueva y aleatoria en cada llamada."""
    if not isinstance(clave, str):
        raise TypeError("La clave debe ser un texto")
    sal = secrets.token_bytes(LONGITUD_SAL)
    resultado = _calcular(clave, sal, parametros)
    texto = f"{ALGORITMO}${parametros.n_exp}${parametros.r}${parametros.p}${resultado.hex()}"
    return ClaveHasheada(password_hash=texto, password_salt=sal.hex())


def verificar_clave(clave: str, password_hash: str, password_salt: str) -> bool:
    """Indica si la clave corresponde al hash. Un hash o sal danados dan False, no error."""
    if not isinstance(clave, str):
        return False
    leido = _leer_parametros(password_hash)
    if leido is None:
        return False
    parametros, esperado = leido
    try:
        sal = bytes.fromhex(password_salt)
    except ValueError:
        return False
    if sal == b"":
        return False
    calculado = _calcular(clave, sal, parametros)
    return hmac.compare_digest(calculado, esperado)


def necesita_nuevo_hash(
    password_hash: str, parametros: ParametrosScrypt = PARAMETROS_ACTUALES
) -> bool:
    """True si el hash es ilegible o se creo con parametros mas debiles que los actuales."""
    leido = _leer_parametros(password_hash)
    if leido is None:
        return True
    guardados, _ = leido
    return (
        guardados.n_exp < parametros.n_exp
        or guardados.r < parametros.r
        or guardados.p < parametros.p
    )
