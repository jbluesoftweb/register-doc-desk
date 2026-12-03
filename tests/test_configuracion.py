import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.politica_clave import ClaveInvalidaError
from registerdoc.domain.rol import Rol
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.security.hashing import ParametrosScrypt, verificar_clave
from registerdoc.services.autenticacion import ServicioAutenticacion
from registerdoc.services.configuracion import ServicioConfiguracion
from registerdoc.services.errores import ConfiguracionYaRealizadaError

RAPIDOS = ParametrosScrypt(n_exp=4, r=1, p=1)  # solo para pruebas
CLAVE = "Tren-azul-47"


@pytest.fixture
def conexion():
    return abrir_base_datos()


@pytest.fixture
def servicio(conexion):
    return ServicioConfiguracion(conexion, parametros_hash=RAPIDOS)


def crear_primero(servicio, **cambios):
    datos = {
        "username": "felix",
        "nombre_completo": "Felix Mendez",
        "clave": CLAVE,
        "confirmacion": CLAVE,
    }
    datos.update(cambios)
    servicio.crear_primer_usuario(**datos)


def test_una_base_nueva_requiere_configuracion_y_despues_ya_no(servicio):
    assert servicio.requiere_configuracion_inicial() is True
    crear_primero(servicio)
    assert servicio.requiere_configuracion_inicial() is False


def test_el_primer_usuario_es_sistemas_activo_y_no_debe_cambiar_su_clave(servicio, conexion):
    crear_primero(servicio)
    usuario = UsuarioRepositorio(conexion).obtener_por_username("felix")

    assert usuario.rol is Rol.SISTEMAS
    assert usuario.activo is True
    assert usuario.debe_cambiar_clave is False
    assert usuario.nombre_completo == "Felix Mendez"
    assert verificar_clave(CLAVE, usuario.password_hash, usuario.password_salt) is True
    assert CLAVE not in usuario.password_hash


def test_despues_del_asistente_se_puede_iniciar_sesion(servicio, conexion):
    crear_primero(servicio)
    acceso = ServicioAutenticacion(conexion, parametros_hash=RAPIDOS)
    assert acceso.iniciar_sesion("felix", CLAVE).rol is Rol.SISTEMAS


def test_una_confirmacion_distinta_se_rechaza_y_no_crea_nada(servicio, conexion):
    with pytest.raises(ClaveInvalidaError) as error:
        crear_primero(servicio, confirmacion="Tren-azul-48")
    assert any("no coinciden" in problema for problema in error.value.problemas)
    assert UsuarioRepositorio(conexion).contar() == 0


@pytest.mark.parametrize("clave", ["corta", "password", "felix", "x" * 129, "        "])
def test_una_clave_que_no_cumple_las_reglas_se_rechaza_y_no_crea_nada(servicio, conexion, clave):
    with pytest.raises(ClaveInvalidaError):
        crear_primero(servicio, clave=clave, confirmacion=clave)
    assert UsuarioRepositorio(conexion).contar() == 0


def test_un_usuario_o_nombre_invalidos_se_rechazan_y_no_crean_nada(servicio, conexion):
    with pytest.raises(ValueError):
        crear_primero(servicio, username="no valido!")
    with pytest.raises(ValueError):
        crear_primero(servicio, nombre_completo="   ")
    assert UsuarioRepositorio(conexion).contar() == 0


def test_solo_se_puede_configurar_una_vez(servicio, conexion):
    crear_primero(servicio)
    with pytest.raises(ConfiguracionYaRealizadaError):
        crear_primero(servicio, username="otro")
    assert UsuarioRepositorio(conexion).contar() == 1


def test_la_configuracion_se_guarda_de_verdad_en_el_archivo(tmp_path):
    ruta = tmp_path / "datos.db"
    conexion = abrir_base_datos(ruta)
    crear_primero(ServicioConfiguracion(conexion, parametros_hash=RAPIDOS))
    conexion.close()

    reabierta = abrir_base_datos(ruta)
    assert ServicioConfiguracion(reabierta).requiere_configuracion_inicial() is False
    assert UsuarioRepositorio(reabierta).obtener_por_username("felix").rol is Rol.SISTEMAS
    reabierta.close()
