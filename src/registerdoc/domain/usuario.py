import re
from dataclasses import dataclass, field

from registerdoc.domain.rol import Rol

USERNAME_MINIMO = 3
USERNAME_MAXIMO = 30
NOMBRE_COMPLETO_MAXIMO = 100

_PATRON_USERNAME = re.compile(r"[a-z0-9._-]+")


@dataclass
class Usuario:
    username: str
    nombre_completo: str
    rol: Rol
    password_hash: str = field(repr=False)
    password_salt: str = field(repr=False)
    activo: bool = True
    debe_cambiar_clave: bool = True
    id: int | None = None

    def __post_init__(self) -> None:
        self.username = self.username.strip().lower()
        if not USERNAME_MINIMO <= len(self.username) <= USERNAME_MAXIMO:
            raise ValueError(
                f"El usuario debe tener entre {USERNAME_MINIMO} y {USERNAME_MAXIMO} caracteres"
            )
        if _PATRON_USERNAME.fullmatch(self.username) is None:
            raise ValueError(
                "El usuario solo admite letras a-z, numeros, punto, guion y guion bajo"
            )

        self.nombre_completo = self.nombre_completo.strip()
        if self.nombre_completo == "":
            raise ValueError("El nombre completo es obligatorio")
        if len(self.nombre_completo) > NOMBRE_COMPLETO_MAXIMO:
            raise ValueError(
                f"El nombre completo no puede superar {NOMBRE_COMPLETO_MAXIMO} caracteres"
            )

        if not isinstance(self.rol, Rol):
            raise TypeError("El rol debe ser un valor de la enumeracion Rol")

        if self.password_hash == "" or self.password_salt == "":
            raise ValueError("El hash y la sal de la contrasena son obligatorios")

    def puede_gestionar(self, otro_rol: Rol) -> bool:
        """Indica si este usuario puede crear, ver y editar usuarios del rol dado."""
        if not self.activo:
            return False
        if self.rol is Rol.SISTEMAS:
            return True
        if self.rol is Rol.ADMIN:
            return otro_rol is Rol.REGISTRADOR
        return False
