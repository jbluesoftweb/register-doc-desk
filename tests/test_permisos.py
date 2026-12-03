import pytest

from registerdoc.domain.permisos import PERMISOS_POR_ROL, Permiso, rol_tiene_permiso
from registerdoc.domain.rol import Rol

R, A, S = Rol.REGISTRADOR, Rol.ADMIN, Rol.SISTEMAS

# La matriz confirmada con el usuario: permiso -> roles que pueden.
MATRIZ = {
    Permiso.DOCUMENTO_REGISTRAR: {R, A, S},
    Permiso.DOCUMENTO_CONSULTAR: {R, A, S},
    Permiso.DOCUMENTO_EDITAR: {A, S},
    Permiso.DOCUMENTO_ANULAR: {A, S},
    Permiso.TIPO_DOC_CONSULTAR: {R, A, S},
    Permiso.TIPO_DOC_GESTIONAR: {R, A, S},
    Permiso.USUARIO_GESTIONAR: {A, S},
    Permiso.BITACORA_CONSULTAR: {A, S},
}


@pytest.mark.parametrize("permiso", list(Permiso))
@pytest.mark.parametrize("rol", list(Rol))
def test_la_matriz_coincide_con_la_confirmada(rol, permiso):
    assert rol_tiene_permiso(rol, permiso) is (rol in MATRIZ[permiso])


def test_la_matriz_cubre_todos_los_permisos():
    assert set(MATRIZ) == set(Permiso)


def test_cada_rol_incluye_los_permisos_del_rol_inferior():
    assert PERMISOS_POR_ROL[R] <= PERMISOS_POR_ROL[A] <= PERMISOS_POR_ROL[S]


def test_la_matriz_no_se_puede_modificar():
    with pytest.raises(TypeError):
        PERMISOS_POR_ROL[R] = frozenset(Permiso)  # type: ignore[index]
    with pytest.raises(AttributeError):
        PERMISOS_POR_ROL[R].add(Permiso.DOCUMENTO_EDITAR)  # type: ignore[attr-defined]
