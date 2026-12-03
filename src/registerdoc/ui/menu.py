from dataclasses import dataclass

from registerdoc.domain.permisos import Permiso, rol_tiene_permiso
from registerdoc.domain.rol import Rol


@dataclass(frozen=True)
class Opcion:
    """Una entrada del menu de inicio. Sin permiso, la ven todos los roles."""

    clave: str
    texto: str
    permiso: Permiso | None = None


OPCIONES = (
    Opcion("documentos", "Documentos", Permiso.DOCUMENTO_CONSULTAR),
    Opcion("tipos_doc", "Tipos de documento", Permiso.TIPO_DOC_CONSULTAR),
    Opcion("usuarios", "Usuarios", Permiso.USUARIO_GESTIONAR),
    Opcion("bitacora", "Bitácora de accesos", Permiso.BITACORA_CONSULTAR),
    Opcion("mi_clave", "Cambiar mi clave"),
)


def opciones_para(rol: Rol) -> list[Opcion]:
    """Las opciones del menu que le corresponden al rol.

    Ocultar una opcion es solo comodidad: quien protege de verdad es cada servicio,
    que vuelve a comprobar el permiso en cada operacion.
    """
    return [
        opcion
        for opcion in OPCIONES
        if opcion.permiso is None or rol_tiene_permiso(rol, opcion.permiso)
    ]
