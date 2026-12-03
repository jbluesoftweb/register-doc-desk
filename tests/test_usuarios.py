from datetime import datetime

import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.evento_acceso import TipoEvento
from registerdoc.domain.politica_clave import CLAVE_MINIMA, validar_clave
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.bitacora_repositorio import BitacoraRepositorio
from registerdoc.repositories.errores import RegistroDuplicadoError, RegistroNoEncontradoError
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.security.hashing import ParametrosScrypt, verificar_clave
from registerdoc.services.autenticacion import ServicioAutenticacion, SesionUsuario
from registerdoc.services.errores import (
    ClaveTemporalPendienteError,
    CredencialesInvalidasError,
    CuentaBloqueadaError,
    OperacionNoPermitidaError,
    PermisoDenegadoError,
    SesionInvalidaError,
)
from registerdoc.services.usuarios import (
    CLAVE_TEMPORAL_LONGITUD,
    CredencialTemporal,
    ServicioUsuarios,
    UsuarioResumen,
)

RAPIDOS = ParametrosScrypt(n_exp=4, r=1, p=1)  # solo para pruebas
AHORA = datetime(2026, 12, 3, 10, 0, 0)
R, A, S = Rol.REGISTRADOR, Rol.ADMIN, Rol.SISTEMAS


@pytest.fixture
def conexion():
    return abrir_base_datos()


@pytest.fixture
def servicio(conexion):
    return ServicioUsuarios(conexion, reloj=lambda: AHORA, parametros_hash=RAPIDOS)


@pytest.fixture
def acceso(conexion):
    return ServicioAutenticacion(conexion, reloj=lambda: AHORA, parametros_hash=RAPIDOS)


@pytest.fixture
def crear_sesion(conexion):
    """Crea un usuario directo en la base (sin pasar por el servicio) y devuelve su sesion."""

    def _crear(rol, username=None, **datos):
        datos.setdefault("debe_cambiar_clave", False)
        usuario = Usuario(username or rol.name.lower(), "Nombre", rol, "hash", "sal", **datos)
        creado = UsuarioRepositorio(conexion).crear(usuario)
        conexion.commit()
        return SesionUsuario(creado.id, creado.username, creado.nombre_completo, rol, False)

    return _crear


@pytest.fixture
def sistemas(crear_sesion):
    return crear_sesion(S)


@pytest.fixture
def admin(crear_sesion):
    return crear_sesion(A)


def leer(conexion, usuario_id):
    return UsuarioRepositorio(conexion).obtener_por_id(usuario_id)


# --- crear ---


@pytest.mark.parametrize(
    ("actor", "rol", "permitido"),
    [
        (S, R, True),
        (S, A, True),
        (S, S, True),
        (A, R, True),
        (A, A, False),
        (A, S, False),
        (R, R, False),
        (R, A, False),
        (R, S, False),
    ],
)
def test_matriz_de_quien_puede_crear_a_quien(
    servicio, crear_sesion, conexion, actor, rol, permitido
):
    sesion = crear_sesion(actor)
    antes = UsuarioRepositorio(conexion).contar()

    if permitido:
        credencial = servicio.crear(sesion, "nuevo.usuario", "Nuevo Usuario", rol)
        assert credencial.usuario.rol is rol
        assert UsuarioRepositorio(conexion).contar() == antes + 1
    else:
        with pytest.raises(PermisoDenegadoError):
            servicio.crear(sesion, "nuevo.usuario", "Nuevo Usuario", rol)
        assert UsuarioRepositorio(conexion).contar() == antes  # no se guardo nada


def test_el_usuario_creado_queda_activo_con_clave_temporal_y_sin_clave_en_claro(
    servicio, sistemas, conexion
):
    credencial = servicio.crear(sistemas, "  Maria.Lopez ", "Maria Lopez", R)

    assert isinstance(credencial, CredencialTemporal)
    assert credencial.usuario.username == "maria.lopez"
    assert credencial.usuario.activo is True
    assert credencial.usuario.debe_cambiar_clave is True
    guardado = leer(conexion, credencial.usuario.id)
    assert guardado.debe_cambiar_clave is True
    assert credencial.clave_temporal not in guardado.password_hash
    assert verificar_clave(
        credencial.clave_temporal, guardado.password_hash, guardado.password_salt
    )


def test_la_clave_temporal_es_aleatoria_larga_y_cumple_las_reglas(servicio, sistemas):
    claves = [servicio.crear(sistemas, f"usuario{n}", "Nombre", R).clave_temporal for n in range(8)]
    assert len(set(claves)) == 8
    for clave in claves:
        assert len(clave) == CLAVE_TEMPORAL_LONGITUD >= CLAVE_MINIMA
        assert validar_clave(clave, "usuario0") == []
        assert not set(clave) & set("IOl01")  # sin caracteres que se confunden


def test_la_clave_temporal_no_aparece_en_el_repr(servicio, sistemas):
    credencial = servicio.crear(sistemas, "maria", "Maria", R)
    assert credencial.clave_temporal not in repr(credencial)


def test_con_la_clave_temporal_se_ingresa_y_se_debe_cambiar(servicio, sistemas, acceso):
    credencial = servicio.crear(sistemas, "maria", "Maria", R)
    sesion = acceso.iniciar_sesion("maria", credencial.clave_temporal)
    assert sesion.debe_cambiar_clave is True

    nueva = acceso.cambiar_clave(sesion, credencial.clave_temporal, "Luna-verde-92")
    assert nueva.debe_cambiar_clave is False


def test_crear_con_un_usuario_repetido_o_invalido_no_guarda_nada(servicio, sistemas, conexion):
    servicio.crear(sistemas, "maria", "Maria", R)
    cantidad = UsuarioRepositorio(conexion).contar()
    with pytest.raises(RegistroDuplicadoError):
        servicio.crear(sistemas, "MARIA", "Otra Maria", R)
    with pytest.raises(ValueError):
        servicio.crear(sistemas, "no valido!", "Nombre", R)
    with pytest.raises(ValueError):
        servicio.crear(sistemas, "pedro", "   ", R)
    with pytest.raises(TypeError):
        servicio.crear(sistemas, "pedro", "Pedro", "SISTEMAS")  # type: ignore[arg-type]
    assert UsuarioRepositorio(conexion).contar() == cantidad


# --- listar y obtener ---


def test_sistemas_ve_a_todos_y_admin_solo_a_los_registradores(servicio, sistemas, admin):
    servicio.crear(sistemas, "reg1", "Reg Uno", R)
    servicio.crear(sistemas, "reg2", "Reg Dos", R)

    de_sistemas = servicio.listar(sistemas)
    de_admin = servicio.listar(admin)

    assert {u.username for u in de_sistemas} == {"sistemas", "admin", "reg1", "reg2"}
    assert [u.username for u in de_admin] == ["reg1", "reg2"]
    assert all(u.rol is R for u in de_admin)


def test_el_registrador_no_puede_listar_ni_obtener(servicio, crear_sesion):
    registrador = crear_sesion(R)
    with pytest.raises(PermisoDenegadoError):
        servicio.listar(registrador)
    with pytest.raises(PermisoDenegadoError):
        servicio.obtener(registrador, registrador.usuario_id)


def test_lo_que_se_lista_no_incluye_ni_hash_ni_sal(servicio, sistemas):
    resumen = servicio.listar(sistemas)[0]
    assert isinstance(resumen, UsuarioResumen)
    assert not hasattr(resumen, "password_hash")
    assert not hasattr(resumen, "password_salt")


def test_admin_solo_puede_obtener_registradores(servicio, sistemas, admin):
    reg = servicio.crear(sistemas, "reg1", "Reg Uno", R).usuario
    assert servicio.obtener(admin, reg.id).username == "reg1"
    with pytest.raises(PermisoDenegadoError):
        servicio.obtener(admin, sistemas.usuario_id)
    with pytest.raises(RegistroNoEncontradoError):
        servicio.obtener(admin, 999)


# --- editar ---


def test_sistemas_edita_nombre_y_rol_de_otros(servicio, sistemas, conexion):
    reg = servicio.crear(sistemas, "reg1", "Reg Uno", R).usuario
    editado = servicio.editar(sistemas, reg.id, "  Registrador Uno ", A)
    assert (editado.nombre_completo, editado.rol) == ("Registrador Uno", A)
    guardado = leer(conexion, reg.id)
    assert (guardado.nombre_completo, guardado.rol) == ("Registrador Uno", A)
    assert guardado.activo is True  # el estado y la clave no se tocan
    assert guardado.password_hash != ""


def test_admin_edita_el_nombre_de_un_registrador_pero_no_su_rol(
    servicio, sistemas, admin, conexion
):
    reg = servicio.crear(sistemas, "reg1", "Reg Uno", R).usuario
    assert servicio.editar(admin, reg.id, "Nombre Nuevo", R).nombre_completo == "Nombre Nuevo"
    with pytest.raises(PermisoDenegadoError):
        servicio.editar(admin, reg.id, "Nombre Nuevo", A)
    with pytest.raises(PermisoDenegadoError):
        servicio.editar(admin, reg.id, "Nombre Nuevo", S)
    assert leer(conexion, reg.id).rol is R


def test_admin_no_puede_editar_a_otros_admin_ni_a_si_mismo_ni_a_sistemas(
    servicio, sistemas, admin, crear_sesion
):
    otro_admin = crear_sesion(A, username="otro.admin")
    for objetivo in (otro_admin.usuario_id, admin.usuario_id, sistemas.usuario_id):
        with pytest.raises(PermisoDenegadoError):
            servicio.editar(admin, objetivo, "Nuevo Nombre", A)


def test_nadie_se_cambia_el_rol_a_si_mismo_pero_si_su_nombre(servicio, sistemas, conexion):
    with pytest.raises(OperacionNoPermitidaError):
        servicio.editar(sistemas, sistemas.usuario_id, "Nombre", R)
    assert leer(conexion, sistemas.usuario_id).rol is S

    editado = servicio.editar(sistemas, sistemas.usuario_id, "Nombre Nuevo", S)
    assert editado.nombre_completo == "Nombre Nuevo"


def test_editar_con_datos_invalidos_no_cambia_nada(servicio, sistemas, conexion):
    reg = servicio.crear(sistemas, "reg1", "Reg Uno", R).usuario
    with pytest.raises(ValueError):
        servicio.editar(sistemas, reg.id, "   ", R)
    with pytest.raises(TypeError):
        servicio.editar(sistemas, reg.id, "Nombre", "ADMIN")  # type: ignore[arg-type]
    with pytest.raises(RegistroNoEncontradoError):
        servicio.editar(sistemas, 999, "Nombre", R)
    assert leer(conexion, reg.id).nombre_completo == "Reg Uno"


# --- restablecer clave ---


def test_restablecer_da_una_clave_temporal_nueva_y_exige_cambiarla(
    servicio, sistemas, admin, acceso, conexion
):
    reg = servicio.crear(sistemas, "reg1", "Reg Uno", R)
    sesion = acceso.iniciar_sesion("reg1", reg.clave_temporal)
    acceso.cambiar_clave(sesion, reg.clave_temporal, "Luna-verde-92")

    nueva = servicio.restablecer_clave(admin, reg.usuario.id)

    assert nueva.clave_temporal != reg.clave_temporal
    assert nueva.usuario.debe_cambiar_clave is True
    assert leer(conexion, reg.usuario.id).debe_cambiar_clave is True
    with pytest.raises(CredencialesInvalidasError):
        acceso.iniciar_sesion("reg1", "Luna-verde-92")  # la clave anterior ya no sirve
    assert acceso.iniciar_sesion("reg1", nueva.clave_temporal).debe_cambiar_clave is True


def test_restablecer_registra_el_cambio_en_la_bitacora(servicio, sistemas, conexion):
    reg = servicio.crear(sistemas, "reg1", "Reg Uno", R).usuario
    servicio.restablecer_clave(sistemas, reg.id)
    ultimo = BitacoraRepositorio(conexion).ultimo_evento("reg1", {TipoEvento.CAMBIO_CLAVE})
    assert ultimo is not None and ultimo.usuario_id == reg.id


def test_restablecer_la_clave_desbloquea_la_cuenta(servicio, sistemas, acceso):
    reg = servicio.crear(sistemas, "reg1", "Reg Uno", R)
    for _ in range(4):
        with pytest.raises(CredencialesInvalidasError):
            acceso.iniciar_sesion("reg1", "clave-equivocada")
    with pytest.raises(CuentaBloqueadaError):
        acceso.iniciar_sesion("reg1", "clave-equivocada")

    nueva = servicio.restablecer_clave(sistemas, reg.usuario.id)
    assert acceso.iniciar_sesion("reg1", nueva.clave_temporal).username == "reg1"


def test_nadie_reinicia_su_propia_clave(servicio, sistemas):
    with pytest.raises(OperacionNoPermitidaError):
        servicio.restablecer_clave(sistemas, sistemas.usuario_id)


def test_restablecer_respeta_a_quien_se_puede_gestionar(servicio, sistemas, admin, crear_sesion):
    otro_admin = crear_sesion(A, username="otro.admin")
    with pytest.raises(PermisoDenegadoError):
        servicio.restablecer_clave(admin, otro_admin.usuario_id)
    with pytest.raises(PermisoDenegadoError):
        servicio.restablecer_clave(admin, sistemas.usuario_id)
    with pytest.raises(RegistroNoEncontradoError):
        servicio.restablecer_clave(sistemas, 999)
    assert servicio.restablecer_clave(sistemas, otro_admin.usuario_id).usuario.rol is A


# --- activar y desactivar ---


def test_desactivar_y_reactivar(servicio, sistemas, acceso, conexion):
    reg = servicio.crear(sistemas, "reg1", "Reg Uno", R)

    assert servicio.establecer_activo(sistemas, reg.usuario.id, False).activo is False
    assert leer(conexion, reg.usuario.id).activo is False
    with pytest.raises(CredencialesInvalidasError):
        acceso.iniciar_sesion("reg1", reg.clave_temporal)

    assert servicio.establecer_activo(sistemas, reg.usuario.id, True).activo is True
    assert acceso.iniciar_sesion("reg1", reg.clave_temporal).username == "reg1"


def test_desactivar_corta_la_sesion_abierta_en_la_siguiente_accion(servicio, sistemas, admin):
    servicio.listar(admin)  # con la sesion abierta, todo funciona
    servicio.establecer_activo(sistemas, admin.usuario_id, False)
    with pytest.raises(SesionInvalidaError):
        servicio.listar(admin)


def test_nadie_se_desactiva_a_si_mismo(servicio, sistemas, conexion):
    with pytest.raises(OperacionNoPermitidaError):
        servicio.establecer_activo(sistemas, sistemas.usuario_id, False)
    assert leer(conexion, sistemas.usuario_id).activo is True


def test_admin_solo_desactiva_registradores(servicio, sistemas, admin, crear_sesion):
    reg = servicio.crear(sistemas, "reg1", "Reg Uno", R).usuario
    otro_admin = crear_sesion(A, username="otro.admin")
    assert servicio.establecer_activo(admin, reg.id, False).activo is False
    for objetivo in (otro_admin.usuario_id, admin.usuario_id, sistemas.usuario_id):
        with pytest.raises(PermisoDenegadoError):
            servicio.establecer_activo(admin, objetivo, False)


def test_siempre_queda_un_sistemas_activo(servicio, crear_sesion, conexion):
    uno = crear_sesion(S, username="sistemas1")
    dos = crear_sesion(S, username="sistemas2")

    servicio.establecer_activo(uno, dos.usuario_id, False)  # uno desactiva a dos: se puede
    with pytest.raises(OperacionNoPermitidaError):
        servicio.establecer_activo(uno, uno.usuario_id, False)  # pero no a si mismo
    with pytest.raises(SesionInvalidaError):
        servicio.establecer_activo(dos, uno.usuario_id, False)  # y dos ya no puede actuar

    activos = [u for u in UsuarioRepositorio(conexion).listar([S]) if u.activo]
    assert [u.username for u in activos] == ["sistemas1"]


# --- generales ---


def test_el_registrador_no_puede_hacer_nada(servicio, crear_sesion, sistemas):
    registrador = crear_sesion(R)
    destino = servicio.crear(sistemas, "reg1", "Reg Uno", R).usuario
    for accion in (
        lambda: servicio.crear(registrador, "nuevo", "Nuevo", R),
        lambda: servicio.editar(registrador, destino.id, "Otro", R),
        lambda: servicio.restablecer_clave(registrador, destino.id),
        lambda: servicio.establecer_activo(registrador, destino.id, False),
    ):
        with pytest.raises(PermisoDenegadoError):
            accion()


def test_el_servicio_no_ofrece_eliminar():
    publicos = {n for n in dir(ServicioUsuarios) if not n.startswith("_")}
    assert publicos == {
        "listar",
        "obtener",
        "crear",
        "editar",
        "restablecer_clave",
        "establecer_activo",
    }


def test_con_clave_temporal_pendiente_no_se_puede_administrar(servicio, crear_sesion):
    temporal = crear_sesion(S, debe_cambiar_clave=True)
    with pytest.raises(ClaveTemporalPendienteError):
        servicio.listar(temporal)
    with pytest.raises(ClaveTemporalPendienteError):
        servicio.crear(temporal, "nuevo", "Nuevo", R)


def test_los_cambios_se_guardan_de_verdad_en_el_archivo(tmp_path):
    ruta = tmp_path / "datos.db"
    conexion = abrir_base_datos(ruta)
    base = Usuario("sistemas", "Sis", S, "hash", "sal", debe_cambiar_clave=False)
    creado = UsuarioRepositorio(conexion).crear(base)
    conexion.commit()
    sesion = SesionUsuario(creado.id, "sistemas", "Sis", S, False)
    servicio = ServicioUsuarios(conexion, reloj=lambda: AHORA, parametros_hash=RAPIDOS)
    credencial = servicio.crear(sesion, "maria", "Maria", R)
    servicio.restablecer_clave(sesion, credencial.usuario.id)
    servicio.establecer_activo(sesion, credencial.usuario.id, False)
    conexion.close()

    reabierta = abrir_base_datos(ruta)
    guardado = UsuarioRepositorio(reabierta).obtener_por_username("maria")
    assert guardado.activo is False
    assert guardado.debe_cambiar_clave is True
    reabierta.close()
