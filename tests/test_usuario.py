import pytest

from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import (
    NOMBRE_COMPLETO_MAXIMO,
    USERNAME_MAXIMO,
    Usuario,
)


def crear(**cambios):
    datos = {
        "username": "ana",
        "nombre_completo": "Ana Perez",
        "rol": Rol.REGISTRADOR,
        "password_hash": "hash-de-prueba",
        "password_salt": "sal-de-prueba",
    }
    datos.update(cambios)
    return Usuario(**datos)


def test_valores_por_defecto():
    usuario = crear()
    assert usuario.activo is True
    assert usuario.debe_cambiar_clave is True
    assert usuario.id is None


def test_el_username_se_limpia_y_pasa_a_minusculas():
    assert crear(username="  Ana.Perez  ").username == "ana.perez"


@pytest.mark.parametrize(
    "username",
    ["ana", "a_b", "a-b", "a.b", "user123", "x" * USERNAME_MAXIMO],
)
def test_username_valido(username):
    assert crear(username=username).username == username


@pytest.mark.parametrize(
    "username",
    ["", "   ", "ab", "x" * (USERNAME_MAXIMO + 1), "ana perez", "ana@correo", "nandu\u00f1"],
)
def test_username_invalido_falla(username):
    with pytest.raises(ValueError):
        crear(username=username)


def test_el_nombre_completo_se_limpia():
    assert crear(nombre_completo="  Ana Perez  ").nombre_completo == "Ana Perez"


@pytest.mark.parametrize("nombre", ["", "   "])
def test_nombre_completo_vacio_falla(nombre):
    with pytest.raises(ValueError):
        crear(nombre_completo=nombre)


def test_nombre_completo_demasiado_largo_falla():
    with pytest.raises(ValueError):
        crear(nombre_completo="x" * (NOMBRE_COMPLETO_MAXIMO + 1))


def test_el_rol_debe_ser_de_la_enumeracion():
    with pytest.raises(TypeError):
        crear(rol="ADMIN")


@pytest.mark.parametrize("campo", ["password_hash", "password_salt"])
def test_hash_y_sal_son_obligatorios(campo):
    with pytest.raises(ValueError):
        crear(**{campo: ""})


def test_el_hash_y_la_sal_no_aparecen_al_imprimir():
    usuario = crear(password_hash="HASH-SECRETO", password_salt="SAL-SECRETA")
    texto = repr(usuario)
    assert "HASH-SECRETO" not in texto
    assert "SAL-SECRETA" not in texto


@pytest.mark.parametrize(
    ("gestor", "objetivo", "esperado"),
    [
        (Rol.REGISTRADOR, Rol.REGISTRADOR, False),
        (Rol.REGISTRADOR, Rol.ADMIN, False),
        (Rol.REGISTRADOR, Rol.SISTEMAS, False),
        (Rol.ADMIN, Rol.REGISTRADOR, True),
        (Rol.ADMIN, Rol.ADMIN, False),
        (Rol.ADMIN, Rol.SISTEMAS, False),
        (Rol.SISTEMAS, Rol.REGISTRADOR, True),
        (Rol.SISTEMAS, Rol.ADMIN, True),
        (Rol.SISTEMAS, Rol.SISTEMAS, True),
    ],
)
def test_puede_gestionar(gestor, objetivo, esperado):
    assert crear(rol=gestor).puede_gestionar(objetivo) is esperado


@pytest.mark.parametrize("gestor", list(Rol))
def test_un_usuario_inactivo_no_gestiona_a_nadie(gestor):
    usuario = crear(rol=gestor, activo=False)
    assert usuario.puede_gestionar(Rol.REGISTRADOR) is False
