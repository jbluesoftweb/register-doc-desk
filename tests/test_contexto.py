import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.rol import Rol
from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.services.errores import SesionInvalidaError
from registerdoc.ui.contexto import Contexto


@pytest.fixture
def conexion():
    return abrir_base_datos()


def test_crear_arma_todos_los_servicios_con_la_misma_conexion(conexion):
    contexto = Contexto.crear(conexion)
    assert contexto.conexion is conexion
    assert contexto.sesion is None
    for servicio in (
        contexto.autenticacion,
        contexto.configuracion,
        contexto.documentos,
        contexto.tipos_doc,
        contexto.usuarios,
        contexto.bitacora,
    ):
        assert servicio is not None


def test_sin_sesion_exigir_sesion_falla(conexion):
    with pytest.raises(SesionInvalidaError):
        Contexto.crear(conexion).exigir_sesion()


def test_con_sesion_exigir_sesion_la_devuelve(conexion):
    contexto = Contexto.crear(conexion)
    sesion = SesionUsuario(1, "ana", "Ana", Rol.REGISTRADOR, False)
    contexto.sesion = sesion
    assert contexto.exigir_sesion() is sesion


def test_el_contexto_funciona_de_punta_a_punta_con_el_asistente_y_el_login(conexion):
    contexto = Contexto.crear(conexion)
    assert contexto.configuracion.requiere_configuracion_inicial() is True
    contexto.configuracion.crear_primer_usuario("felix", "Felix", "Tren-azul-47", "Tren-azul-47")
    contexto.sesion = contexto.autenticacion.iniciar_sesion("felix", "Tren-azul-47")
    assert contexto.exigir_sesion().rol is Rol.SISTEMAS
    assert contexto.tipos_doc.listar(contexto.sesion)[0].nombre == "Informe"
