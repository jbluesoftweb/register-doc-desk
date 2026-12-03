from enum import Enum
from types import MappingProxyType

from registerdoc.domain.rol import Rol


class Permiso(Enum):
    """Cada accion que la aplicacion protege.

    USUARIO_GESTIONAR dice que el rol puede administrar usuarios; sobre que roles
    lo decide Usuario.puede_gestionar (ADMIN solo sobre REGISTRADOR, SISTEMAS sobre todos).
    """

    DOCUMENTO_REGISTRAR = "documento_registrar"
    DOCUMENTO_CONSULTAR = "documento_consultar"
    DOCUMENTO_EDITAR = "documento_editar"
    DOCUMENTO_ANULAR = "documento_anular"
    TIPO_DOC_CONSULTAR = "tipo_doc_consultar"
    TIPO_DOC_GESTIONAR = "tipo_doc_gestionar"
    USUARIO_GESTIONAR = "usuario_gestionar"
    BITACORA_CONSULTAR = "bitacora_consultar"


_PERMISOS_REGISTRADOR = frozenset(
    {
        Permiso.DOCUMENTO_REGISTRAR,
        Permiso.DOCUMENTO_CONSULTAR,
        Permiso.TIPO_DOC_CONSULTAR,
        Permiso.TIPO_DOC_GESTIONAR,
    }
)

_PERMISOS_ADMIN = _PERMISOS_REGISTRADOR | {
    Permiso.DOCUMENTO_EDITAR,
    Permiso.DOCUMENTO_ANULAR,
    Permiso.USUARIO_GESTIONAR,
    Permiso.BITACORA_CONSULTAR,
}

# SISTEMAS tiene los mismos permisos que ADMIN; la diferencia esta en a quien puede
# administrar (ver Usuario.puede_gestionar).
_PERMISOS_SISTEMAS = _PERMISOS_ADMIN

# Solo lectura: nadie puede modificar la matriz en tiempo de ejecucion.
PERMISOS_POR_ROL = MappingProxyType(
    {
        Rol.REGISTRADOR: _PERMISOS_REGISTRADOR,
        Rol.ADMIN: _PERMISOS_ADMIN,
        Rol.SISTEMAS: _PERMISOS_SISTEMAS,
    }
)


def rol_tiene_permiso(rol: Rol, permiso: Permiso) -> bool:
    return permiso in PERMISOS_POR_ROL[rol]
