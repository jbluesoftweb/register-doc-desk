from datetime import datetime, timedelta

import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.evento_acceso import TipoEvento
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.security.hashing import ParametrosScrypt, hashear_clave
from registerdoc.services.autenticacion import ServicioAutenticacion, SesionUsuario
from registerdoc.services.bitacora import ServicioBitacora
from registerdoc.services.errores import (
    ClaveTemporalPendienteError,
    CredencialesInvalidasError,
    PermisoDenegadoError,
    SesionInvalidaError,
)

RAPIDOS = ParametrosScrypt(n_exp=4, r=1, p=1)  # solo para pruebas
CLAVE = "Tren-azul-47"
AHORA = datetime(2026, 12, 3, 10, 0, 0)


@pytest.fixture
def conexion():
    return abrir_base_datos()


@pytest.fixture
def servicio(conexion):
    return ServicioBitacora(conexion)


@pytest.fixture
def crear_usuario(conexion):
    """Crea un usuario con clave real (para poder iniciar sesion) y devuelve su nombre."""

    def _crear(rol, **datos):
        clave = hashear_clave(CLAVE, RAPIDOS)
        datos.setdefault("debe_cambiar_clave", False)
        username = rol.name.lower()
        usuario = Usuario(
            username, "Nombre", rol, clave.password_hash, clave.password_salt, **datos
        )
        UsuarioRepositorio(conexion).crear(usuario)
        conexion.commit()
        return username

    return _crear


@pytest.fixture
def reloj():
    ahora = [AHORA]

    def _reloj():
        ahora[0] += timedelta(seconds=1)
        return ahora[0]

    return _reloj


@pytest.fixture
def acceso(conexion, reloj):
    return ServicioAutenticacion(conexion, reloj=reloj, parametros_hash=RAPIDOS)


def entrar(acceso, crear_usuario, rol):
    return acceso.iniciar_sesion(crear_usuario(rol), CLAVE)


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.SISTEMAS])
def test_admin_y_sistemas_consultan_los_accesos(servicio, acceso, crear_usuario, rol):
    sesion = entrar(acceso, crear_usuario, rol)
    acceso.cerrar_sesion(sesion)

    pagina = servicio.consultar(sesion)

    assert pagina.total == 2
    assert [e.evento for e in pagina.eventos] == [TipoEvento.LOGOUT, TipoEvento.LOGIN_OK]
    assert pagina.eventos[0].username_intentado == rol.name.lower()


def test_el_registrador_no_puede_consultar(servicio, acceso, crear_usuario):
    sesion = entrar(acceso, crear_usuario, Rol.REGISTRADOR)
    with pytest.raises(PermisoDenegadoError):
        servicio.consultar(sesion)


def test_la_bitacora_muestra_fallos_de_usuarios_que_no_existen(servicio, acceso, crear_usuario):
    sesion = entrar(acceso, crear_usuario, Rol.ADMIN)
    with pytest.raises(CredencialesInvalidasError):
        acceso.iniciar_sesion("intruso", "cualquier-cosa")

    ultimo = servicio.consultar(sesion).eventos[0]
    assert ultimo.evento is TipoEvento.LOGIN_FALLIDO
    assert ultimo.username_intentado == "intruso"
    assert ultimo.usuario_id is None


def test_los_eventos_vienen_del_mas_reciente_al_mas_antiguo_y_se_paginan(
    servicio, acceso, crear_usuario
):
    sesion = entrar(acceso, crear_usuario, Rol.SISTEMAS)
    for _ in range(4):
        with pytest.raises(CredencialesInvalidasError):
            acceso.iniciar_sesion("intruso", "cualquier-cosa")

    primera = servicio.consultar(sesion, pagina=1, tamano=2)
    ultima = servicio.consultar(sesion, pagina=3, tamano=2)

    assert (primera.total, primera.total_paginas, len(primera.eventos)) == (5, 3, 2)
    assert all(e.evento is TipoEvento.LOGIN_FALLIDO for e in primera.eventos)
    assert primera.eventos[0].fecha_hora > primera.eventos[1].fecha_hora
    assert [e.evento for e in ultima.eventos] == [TipoEvento.LOGIN_OK]


@pytest.mark.parametrize(("pagina", "tamano"), [(0, 20), (-1, 20), (1, 0), (1, 101)])
def test_una_pagina_o_tamano_invalidos_se_rechazan(servicio, acceso, crear_usuario, pagina, tamano):
    sesion = entrar(acceso, crear_usuario, Rol.SISTEMAS)
    with pytest.raises(ValueError):
        servicio.consultar(sesion, pagina=pagina, tamano=tamano)


def test_con_sesion_invalida_o_clave_temporal_pendiente_no_se_consulta(
    servicio, crear_usuario, conexion
):
    fantasma = SesionUsuario(999, "fantasma", "Nadie", Rol.SISTEMAS, False)
    with pytest.raises(SesionInvalidaError):
        servicio.consultar(fantasma)

    crear_usuario(Rol.SISTEMAS, debe_cambiar_clave=True)
    temporal = SesionUsuario(1, "sistemas", "Nombre", Rol.SISTEMAS, False)
    with pytest.raises(ClaveTemporalPendienteError):
        servicio.consultar(temporal)


def test_el_servicio_solo_consulta():
    publicos = {n for n in dir(ServicioBitacora) if not n.startswith("_")}
    assert publicos == {"consultar"}
