from datetime import datetime, timedelta

import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.evento_acceso import EventoAcceso, TipoEvento
from registerdoc.domain.politica_clave import ClaveInvalidaError
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.bitacora_repositorio import BitacoraRepositorio
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.security.hashing import ParametrosScrypt, hashear_clave, verificar_clave
from registerdoc.services import autenticacion
from registerdoc.services.autenticacion import ServicioAutenticacion, SesionUsuario
from registerdoc.services.errores import (
    AutenticacionError,
    ClaveActualIncorrectaError,
    CredencialesInvalidasError,
    CuentaBloqueadaError,
    SesionInvalidaError,
)

RAPIDOS = ParametrosScrypt(n_exp=4, r=1, p=1)  # solo para pruebas
CLAVE = "Tren-azul-47"
INICIO = datetime(2026, 3, 10, 9, 0, 0)


class RelojDePrueba:
    def __init__(self):
        self.ahora = INICIO

    def __call__(self):
        return self.ahora

    def avanzar(self, **tiempo):
        self.ahora += timedelta(**tiempo)


@pytest.fixture
def conexion():
    return abrir_base_datos()


@pytest.fixture
def reloj():
    return RelojDePrueba()


@pytest.fixture
def servicio(conexion, reloj):
    return ServicioAutenticacion(conexion, reloj=reloj, parametros_hash=RAPIDOS)


@pytest.fixture
def crear_usuario(conexion):
    def crear(username="ana", rol=Rol.REGISTRADOR, activo=True, debe_cambiar=True, params=RAPIDOS):
        clave = hashear_clave(CLAVE, params)
        usuario = Usuario(
            username=username,
            nombre_completo="Ana Perez",
            rol=rol,
            password_hash=clave.password_hash,
            password_salt=clave.password_salt,
            activo=activo,
            debe_cambiar_clave=debe_cambiar,
        )
        creado = UsuarioRepositorio(conexion).crear(usuario)
        conexion.commit()
        return creado

    return crear


def eventos(conexion):
    """Tipos de evento registrados, del mas antiguo al mas reciente."""
    pagina = BitacoraRepositorio(conexion).listar(tamano=100)
    return [e.evento for e in reversed(pagina.eventos)]


def fallar(servicio, veces, username="ana", reloj=None, cada=None):
    for _ in range(veces):
        with pytest.raises(AutenticacionError):
            servicio.iniciar_sesion(username, "clave-equivocada")
        if reloj is not None and cada is not None:
            reloj.avanzar(**cada)


def test_un_ingreso_correcto_devuelve_la_sesion_sin_datos_de_la_clave(
    servicio, crear_usuario, conexion
):
    ana = crear_usuario(rol=Rol.ADMIN)
    sesion = servicio.iniciar_sesion("ana", CLAVE)

    assert sesion == SesionUsuario(
        usuario_id=ana.id,
        username="ana",
        nombre_completo="Ana Perez",
        rol=Rol.ADMIN,
        debe_cambiar_clave=True,
    )
    assert not hasattr(sesion, "password_hash")
    assert eventos(conexion) == [TipoEvento.LOGIN_OK]


def test_el_usuario_se_busca_sin_importar_mayusculas_ni_espacios(servicio, crear_usuario):
    crear_usuario()
    assert servicio.iniciar_sesion("  ANA ", CLAVE).username == "ana"


def test_una_clave_incorrecta_se_rechaza_y_se_registra_con_el_usuario(
    servicio, crear_usuario, conexion
):
    ana = crear_usuario()
    with pytest.raises(CredencialesInvalidasError):
        servicio.iniciar_sesion("ana", "clave-equivocada")

    evento = BitacoraRepositorio(conexion).listar().eventos[0]
    assert (evento.evento, evento.usuario_id, evento.username_intentado) == (
        TipoEvento.LOGIN_FALLIDO,
        ana.id,
        "ana",
    )


def test_un_usuario_inexistente_da_exactamente_el_mismo_error_y_se_registra(
    servicio, crear_usuario, conexion
):
    crear_usuario()
    with pytest.raises(CredencialesInvalidasError) as clave_mala:
        servicio.iniciar_sesion("ana", "clave-equivocada")
    with pytest.raises(CredencialesInvalidasError) as no_existe:
        servicio.iniciar_sesion("fantasma", CLAVE)

    assert str(clave_mala.value) == str(no_existe.value) == "Usuario o clave incorrectos."
    evento = BitacoraRepositorio(conexion).listar().eventos[0]
    assert (evento.evento, evento.usuario_id, evento.username_intentado) == (
        TipoEvento.LOGIN_FALLIDO,
        None,
        "fantasma",
    )


def test_un_usuario_inactivo_no_entra_ni_con_la_clave_correcta(servicio, crear_usuario, conexion):
    crear_usuario(activo=False)
    with pytest.raises(CredencialesInvalidasError):
        servicio.iniciar_sesion("ana", CLAVE)
    assert eventos(conexion) == [TipoEvento.LOGIN_FALLIDO]


def test_una_clave_que_no_es_texto_se_rechaza_sin_romper(servicio, crear_usuario):
    crear_usuario()
    with pytest.raises(CredencialesInvalidasError):
        servicio.iniciar_sesion("ana", None)


def test_una_clave_enorme_se_rechaza_sin_calcular_el_hash(
    servicio, crear_usuario, monkeypatch, conexion
):
    crear_usuario()

    def no_deberia_llamarse(*argumentos):
        raise AssertionError("No se debe calcular el hash de una clave enorme")

    monkeypatch.setattr(autenticacion, "verificar_clave", no_deberia_llamarse)
    with pytest.raises(CredencialesInvalidasError):
        servicio.iniciar_sesion("ana", "x" * 100_000)
    assert eventos(conexion) == [TipoEvento.LOGIN_FALLIDO]


def test_con_usuario_inexistente_igual_se_calcula_un_hash_para_igualar_tiempos(
    servicio, monkeypatch
):
    llamadas = []
    original = autenticacion.verificar_clave

    def espiar(*argumentos):
        llamadas.append(argumentos)
        return original(*argumentos)

    monkeypatch.setattr(autenticacion, "verificar_clave", espiar)
    with pytest.raises(CredencialesInvalidasError):
        servicio.iniciar_sesion("fantasma", CLAVE)
    assert len(llamadas) == 1


def test_al_quinto_fallo_se_bloquea_y_se_registra_el_bloqueo(servicio, crear_usuario, conexion):
    crear_usuario()
    fallar(servicio, 4)
    with pytest.raises(CuentaBloqueadaError) as bloqueo:
        servicio.iniciar_sesion("ana", "clave-equivocada")

    assert bloqueo.value.minutos_restantes == 15
    assert eventos(conexion) == [TipoEvento.LOGIN_FALLIDO] * 5 + [TipoEvento.BLOQUEO]


def test_bloqueada_no_entra_ni_con_la_clave_correcta_y_no_se_registra_nada_mas(
    servicio, crear_usuario, conexion, reloj
):
    crear_usuario()
    fallar(servicio, 5)
    cantidad = len(eventos(conexion))

    reloj.avanzar(minutes=5)
    with pytest.raises(CuentaBloqueadaError) as bloqueo:
        servicio.iniciar_sesion("ana", CLAVE)

    assert bloqueo.value.minutos_restantes == 10
    assert len(eventos(conexion)) == cantidad


def test_el_bloqueo_dura_15_minutos_exactos_desde_el_quinto_fallo(servicio, crear_usuario, reloj):
    crear_usuario()
    fallar(servicio, 5)

    reloj.avanzar(minutes=14, seconds=59)
    with pytest.raises(CuentaBloqueadaError):
        servicio.iniciar_sesion("ana", CLAVE)

    reloj.avanzar(seconds=1)
    assert servicio.iniciar_sesion("ana", CLAVE).username == "ana"


def test_el_bloqueo_dura_15_minutos_aunque_los_fallos_se_repartan_en_14(
    servicio, crear_usuario, reloj
):
    crear_usuario()
    fallar(servicio, 5, reloj=reloj, cada={"minutes": 3, "seconds": 30})  # 0, 3:30, ... 14:00
    # el reloj quedo en 17:30; el quinto fallo fue a los 14:00, el bloqueo llega hasta los 29:00
    with pytest.raises(CuentaBloqueadaError):
        servicio.iniciar_sesion("ana", CLAVE)

    reloj.ahora = INICIO + timedelta(minutes=28, seconds=59)
    with pytest.raises(CuentaBloqueadaError):
        servicio.iniciar_sesion("ana", CLAVE)
    reloj.ahora = INICIO + timedelta(minutes=29)
    assert servicio.iniciar_sesion("ana", CLAVE).username == "ana"


def test_fallos_muy_espaciados_no_bloquean(servicio, crear_usuario, reloj):
    crear_usuario()
    fallar(servicio, 5, reloj=reloj, cada={"minutes": 4})  # 0, 4, 8, 12, 16: abarcan 16 min
    assert servicio.iniciar_sesion("ana", CLAVE).username == "ana"


def test_un_ingreso_correcto_reinicia_la_cuenta(servicio, crear_usuario):
    crear_usuario()
    fallar(servicio, 4)
    servicio.iniciar_sesion("ana", CLAVE)
    fallar(servicio, 4)  # 8 fallos en total, pero solo 4 desde el ultimo ingreso
    with pytest.raises(CuentaBloqueadaError):
        servicio.iniciar_sesion("ana", "clave-equivocada")  # el quinto desde el ingreso


def test_un_cambio_de_clave_tambien_reinicia_la_cuenta(servicio, crear_usuario, conexion, reloj):
    ana = crear_usuario()
    fallar(servicio, 5)
    reloj.avanzar(minutes=1)
    BitacoraRepositorio(conexion).registrar(
        EventoAcceso(TipoEvento.CAMBIO_CLAVE, "ana", reloj(), usuario_id=ana.id)
    )
    conexion.commit()

    reloj.avanzar(minutes=1)
    assert servicio.iniciar_sesion("ana", CLAVE).username == "ana"


def test_un_usuario_inexistente_tambien_se_bloquea_sin_revelar_que_no_existe(servicio, conexion):
    fallar(servicio, 4, username="fantasma")
    with pytest.raises(CuentaBloqueadaError):
        servicio.iniciar_sesion("fantasma", "lo-que-sea")


def test_el_bloqueo_es_por_usuario(servicio, crear_usuario):
    crear_usuario("ana")
    crear_usuario("beto")
    fallar(servicio, 5, username="ana")
    assert servicio.iniciar_sesion("beto", CLAVE).username == "beto"


def test_pasado_el_bloqueo_los_fallos_empiezan_de_cero(servicio, crear_usuario, reloj):
    crear_usuario()
    fallar(servicio, 5)
    reloj.avanzar(minutes=15)

    fallar(servicio, 4)  # cuatro fallos nuevos: todavia no bloquean
    with pytest.raises(CuentaBloqueadaError):
        servicio.iniciar_sesion("ana", "clave-equivocada")  # el quinto nuevo, si


def test_un_hash_mas_debil_que_los_parametros_actuales_se_actualiza_al_ingresar(
    conexion, crear_usuario, reloj
):
    ana = crear_usuario(debe_cambiar=False, params=RAPIDOS)
    antes = UsuarioRepositorio(conexion).obtener_por_id(ana.id)
    mas_fuerte = ParametrosScrypt(n_exp=5, r=1, p=1)
    servicio = ServicioAutenticacion(conexion, reloj=reloj, parametros_hash=mas_fuerte)

    sesion = servicio.iniciar_sesion("ana", CLAVE)

    despues = UsuarioRepositorio(conexion).obtener_por_id(ana.id)
    assert despues.password_hash.startswith("scrypt$5$1$1$")
    assert despues.password_hash != antes.password_hash
    assert despues.password_salt != antes.password_salt
    assert despues.debe_cambiar_clave is False  # el indicador se conserva
    assert sesion.debe_cambiar_clave is False
    assert verificar_clave(CLAVE, despues.password_hash, despues.password_salt) is True


def test_un_hash_con_los_parametros_actuales_no_se_toca(servicio, crear_usuario, conexion):
    ana = crear_usuario()
    antes = UsuarioRepositorio(conexion).obtener_por_id(ana.id)
    servicio.iniciar_sesion("ana", CLAVE)
    assert UsuarioRepositorio(conexion).obtener_por_id(ana.id) == antes


def test_cerrar_sesion_registra_logout_y_la_expiracion_registra_sesion_expirada(
    servicio, crear_usuario, conexion
):
    crear_usuario()
    sesion = servicio.iniciar_sesion("ana", CLAVE)
    servicio.cerrar_sesion(sesion)
    servicio.cerrar_sesion(sesion, expirada=True)

    assert eventos(conexion) == [
        TipoEvento.LOGIN_OK,
        TipoEvento.LOGOUT,
        TipoEvento.SESION_EXPIRADA,
    ]
    ultimo = BitacoraRepositorio(conexion).listar().eventos[0]
    assert (ultimo.usuario_id, ultimo.username_intentado) == (sesion.usuario_id, "ana")


def test_todo_se_guarda_de_verdad_en_el_archivo(tmp_path, reloj):
    ruta = tmp_path / "datos.db"
    conexion = abrir_base_datos(ruta)
    clave = hashear_clave(CLAVE, RAPIDOS)
    ana = Usuario("ana", "Ana Perez", Rol.REGISTRADOR, clave.password_hash, clave.password_salt)
    UsuarioRepositorio(conexion).crear(ana)
    conexion.commit()

    servicio = ServicioAutenticacion(conexion, reloj=reloj, parametros_hash=RAPIDOS)
    with pytest.raises(CredencialesInvalidasError):
        servicio.iniciar_sesion("ana", "clave-equivocada")
    servicio.iniciar_sesion("ana", CLAVE)
    conexion.close()

    reabierta = abrir_base_datos(ruta)
    assert eventos(reabierta) == [TipoEvento.LOGIN_FALLIDO, TipoEvento.LOGIN_OK]
    reabierta.close()


def test_los_errores_de_autenticacion_comparten_una_base(servicio):
    assert issubclass(CredencialesInvalidasError, AutenticacionError)
    assert issubclass(CuentaBloqueadaError, AutenticacionError)


# --- cambio de la propia clave ---

CLAVE_NUEVA = "Luna-verde-92"


def iniciar(servicio, crear_usuario, **datos):
    crear_usuario(**datos)
    return servicio.iniciar_sesion("ana", CLAVE)


def test_cambiar_clave_guarda_la_nueva_apaga_el_indicador_y_registra_el_cambio(
    servicio, crear_usuario, conexion
):
    sesion = iniciar(servicio, crear_usuario)
    assert sesion.debe_cambiar_clave is True

    nueva_sesion = servicio.cambiar_clave(sesion, CLAVE, CLAVE_NUEVA)

    assert nueva_sesion.debe_cambiar_clave is False
    assert nueva_sesion == SesionUsuario(
        sesion.usuario_id, "ana", "Ana Perez", Rol.REGISTRADOR, debe_cambiar_clave=False
    )
    guardado = UsuarioRepositorio(conexion).obtener_por_id(sesion.usuario_id)
    assert guardado.debe_cambiar_clave is False
    assert verificar_clave(CLAVE_NUEVA, guardado.password_hash, guardado.password_salt) is True
    assert verificar_clave(CLAVE, guardado.password_hash, guardado.password_salt) is False
    assert eventos(conexion)[-1] is TipoEvento.CAMBIO_CLAVE


def test_despues_de_cambiarla_se_entra_con_la_nueva_y_no_con_la_vieja(servicio, crear_usuario):
    sesion = iniciar(servicio, crear_usuario)
    servicio.cambiar_clave(sesion, CLAVE, CLAVE_NUEVA)

    with pytest.raises(CredencialesInvalidasError):
        servicio.iniciar_sesion("ana", CLAVE)
    assert servicio.iniciar_sesion("ana", CLAVE_NUEVA).debe_cambiar_clave is False


def test_la_clave_nueva_se_guarda_con_los_parametros_actuales(conexion, crear_usuario, reloj):
    mas_fuerte = ParametrosScrypt(n_exp=5, r=1, p=1)
    servicio = ServicioAutenticacion(conexion, reloj=reloj, parametros_hash=mas_fuerte)
    ana = crear_usuario()
    sesion = servicio.iniciar_sesion("ana", CLAVE)

    servicio.cambiar_clave(sesion, CLAVE, CLAVE_NUEVA)
    assert (
        UsuarioRepositorio(conexion)
        .obtener_por_id(ana.id)
        .password_hash.startswith("scrypt$5$1$1$")
    )


def test_con_la_clave_actual_incorrecta_no_cambia_nada_y_cuenta_como_intento_fallido(
    servicio, crear_usuario, conexion
):
    sesion = iniciar(servicio, crear_usuario)
    antes = UsuarioRepositorio(conexion).obtener_por_id(sesion.usuario_id)

    with pytest.raises(ClaveActualIncorrectaError):
        servicio.cambiar_clave(sesion, "clave-equivocada", CLAVE_NUEVA)

    assert UsuarioRepositorio(conexion).obtener_por_id(sesion.usuario_id) == antes
    assert eventos(conexion)[-1] is TipoEvento.LOGIN_FALLIDO


def test_adivinar_la_clave_actual_desde_una_sesion_abierta_termina_en_bloqueo(
    servicio, crear_usuario
):
    sesion = iniciar(servicio, crear_usuario)
    for _ in range(4):
        with pytest.raises(ClaveActualIncorrectaError):
            servicio.cambiar_clave(sesion, "clave-equivocada", CLAVE_NUEVA)
    with pytest.raises(CuentaBloqueadaError):
        servicio.cambiar_clave(sesion, "clave-equivocada", CLAVE_NUEVA)

    with pytest.raises(CuentaBloqueadaError):  # ni siquiera con la clave correcta
        servicio.cambiar_clave(sesion, CLAVE, CLAVE_NUEVA)
    with pytest.raises(CuentaBloqueadaError):
        servicio.iniciar_sesion("ana", CLAVE)


@pytest.mark.parametrize("clave_nueva", ["corta", "password", "ana", "x" * 129, "        "])
def test_una_clave_nueva_que_no_cumple_las_reglas_se_rechaza_sin_penalizar(
    servicio, crear_usuario, conexion, clave_nueva
):
    sesion = iniciar(servicio, crear_usuario)
    cantidad = len(eventos(conexion))

    with pytest.raises(ClaveInvalidaError) as error:
        servicio.cambiar_clave(sesion, CLAVE, clave_nueva)

    assert error.value.problemas != []
    assert len(eventos(conexion)) == cantidad  # no se registro ni fallo ni cambio
    assert servicio.iniciar_sesion("ana", CLAVE).username == "ana"  # la clave sigue igual


def test_la_clave_nueva_debe_ser_distinta_de_la_actual(servicio, crear_usuario):
    sesion = iniciar(servicio, crear_usuario)
    with pytest.raises(ClaveInvalidaError) as error:
        servicio.cambiar_clave(sesion, CLAVE, CLAVE)
    assert any("distinta" in problema for problema in error.value.problemas)


def test_si_la_sesion_ya_no_es_valida_no_se_cambia_nada(servicio, crear_usuario, conexion):
    sesion = iniciar(servicio, crear_usuario)
    ana = UsuarioRepositorio(conexion).obtener_por_id(sesion.usuario_id)
    ana.activo = False
    UsuarioRepositorio(conexion).actualizar_perfil(ana)
    conexion.commit()

    with pytest.raises(SesionInvalidaError):
        servicio.cambiar_clave(sesion, CLAVE, CLAVE_NUEVA)

    fantasma = SesionUsuario(999, "fantasma", "Nadie", Rol.REGISTRADOR, debe_cambiar_clave=False)
    with pytest.raises(SesionInvalidaError):
        servicio.cambiar_clave(fantasma, CLAVE, CLAVE_NUEVA)


def test_el_cambio_de_clave_se_guarda_de_verdad_en_el_archivo(tmp_path, reloj):
    ruta = tmp_path / "datos.db"
    conexion = abrir_base_datos(ruta)
    clave = hashear_clave(CLAVE, RAPIDOS)
    ana = Usuario("ana", "Ana Perez", Rol.REGISTRADOR, clave.password_hash, clave.password_salt)
    UsuarioRepositorio(conexion).crear(ana)
    conexion.commit()
    servicio = ServicioAutenticacion(conexion, reloj=reloj, parametros_hash=RAPIDOS)
    servicio.cambiar_clave(servicio.iniciar_sesion("ana", CLAVE), CLAVE, CLAVE_NUEVA)
    conexion.close()

    reabierta = abrir_base_datos(ruta)
    nuevo = ServicioAutenticacion(reabierta, reloj=reloj, parametros_hash=RAPIDOS)
    assert nuevo.iniciar_sesion("ana", CLAVE_NUEVA).debe_cambiar_clave is False
    reabierta.close()
