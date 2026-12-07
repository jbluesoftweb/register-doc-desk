import sqlite3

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


def _con_sesion_iniciada(conexion):
    contexto = Contexto.crear(conexion)
    contexto.configuracion.crear_primer_usuario("felix", "Felix", "Tren-azul-47", "Tren-azul-47")
    contexto.sesion = contexto.autenticacion.iniciar_sesion("felix", "Tren-azul-47")
    return contexto


def _eventos(conexion):
    filas = conexion.execute("SELECT username_intentado, evento FROM bitacora_acceso ORDER BY id")
    return [tuple(fila) for fila in filas]


def test_terminar_sesion_registra_el_logout_y_olvida_la_sesion(conexion):
    contexto = _con_sesion_iniciada(conexion)

    contexto.terminar_sesion()

    assert contexto.sesion is None
    assert _eventos(conexion) == [("felix", "LOGIN_OK"), ("felix", "LOGOUT")]


def test_terminar_sesion_expirada_registra_sesion_expirada(conexion):
    contexto = _con_sesion_iniciada(conexion)

    contexto.terminar_sesion(expirada=True)

    assert contexto.sesion is None
    assert _eventos(conexion)[-1] == ("felix", "SESION_EXPIRADA")


def test_terminar_sesion_sin_sesion_no_hace_nada(conexion):
    contexto = Contexto.crear(conexion)

    contexto.terminar_sesion()

    assert contexto.sesion is None
    assert _eventos(conexion) == []


def test_terminar_sesion_dos_veces_registra_un_solo_logout(conexion):
    contexto = _con_sesion_iniciada(conexion)

    contexto.terminar_sesion()
    contexto.terminar_sesion()

    assert [evento for _, evento in _eventos(conexion)].count("LOGOUT") == 1


def test_si_falla_el_registro_la_sesion_igual_queda_cerrada(conexion):
    contexto = _con_sesion_iniciada(conexion)
    conexion.execute("DROP TABLE bitacora_acceso")

    with pytest.raises(sqlite3.Error):
        contexto.terminar_sesion()

    assert contexto.sesion is None
