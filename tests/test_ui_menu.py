import pytest

from registerdoc.domain.rol import Rol
from registerdoc.ui.menu import OPCIONES, opciones_para


def claves(rol):
    return [opcion.clave for opcion in opciones_para(rol)]


def test_el_registrador_no_ve_usuarios_ni_bitacora():
    assert claves(Rol.REGISTRADOR) == ["documentos", "tipos_doc", "mi_clave"]


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.SISTEMAS])
def test_admin_y_sistemas_ven_todo(rol):
    assert claves(rol) == [opcion.clave for opcion in OPCIONES]


@pytest.mark.parametrize("rol", list(Rol))
def test_todos_pueden_cambiar_su_propia_clave(rol):
    assert "mi_clave" in claves(rol)


def test_las_claves_de_las_opciones_no_se_repiten():
    claves_todas = [opcion.clave for opcion in OPCIONES]
    assert len(claves_todas) == len(set(claves_todas))
