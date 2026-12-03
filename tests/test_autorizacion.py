import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.permisos import Permiso
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.services.autorizacion import Autorizador
from registerdoc.services.errores import (
    AutorizacionError,
    ClaveTemporalPendienteError,
    PermisoDenegadoError,
    SesionInvalidaError,
)


@pytest.fixture
def conexion():
    return abrir_base_datos()


@pytest.fixture
def autorizador(conexion):
    return Autorizador(conexion)


@pytest.fixture
def crear(conexion):
    def _crear(username="ana", rol=Rol.REGISTRADOR, **datos):
        datos.setdefault("debe_cambiar_clave", False)
        usuario = Usuario(username, "Nombre Completo", rol, "hash", "sal", **datos)
        creado = UsuarioRepositorio(conexion).crear(usuario)
        conexion.commit()
        return creado

    return _crear


def sesion_de(usuario, rol=None):
    return SesionUsuario(
        usuario.id, usuario.username, usuario.nombre_completo, rol or usuario.rol, False
    )


def test_devuelve_al_usuario_leido_de_la_base_si_tiene_permiso(autorizador, crear):
    ana = crear(rol=Rol.ADMIN)
    usuario = autorizador.exigir(sesion_de(ana), Permiso.DOCUMENTO_EDITAR)
    assert usuario.id == ana.id
    assert usuario.rol is Rol.ADMIN


def test_un_rol_sin_permiso_es_denegado(autorizador, crear):
    ana = crear(rol=Rol.REGISTRADOR)
    with pytest.raises(PermisoDenegadoError):
        autorizador.exigir(sesion_de(ana), Permiso.DOCUMENTO_EDITAR)


def test_no_se_fia_del_rol_que_dice_la_sesion(autorizador, crear):
    ana = crear(rol=Rol.REGISTRADOR)
    sesion_falsa = sesion_de(ana, rol=Rol.SISTEMAS)  # la sesion afirma SISTEMAS
    with pytest.raises(PermisoDenegadoError):
        autorizador.exigir(sesion_falsa, Permiso.USUARIO_GESTIONAR)


def test_un_cambio_de_rol_se_nota_con_la_sesion_abierta(autorizador, crear, conexion):
    ana = crear(rol=Rol.ADMIN)
    sesion = sesion_de(ana)
    autorizador.exigir(sesion, Permiso.BITACORA_CONSULTAR)

    ana.rol = Rol.REGISTRADOR
    UsuarioRepositorio(conexion).actualizar_perfil(ana)
    conexion.commit()

    with pytest.raises(PermisoDenegadoError):
        autorizador.exigir(sesion, Permiso.BITACORA_CONSULTAR)


def test_un_usuario_desactivado_pierde_la_sesion(autorizador, crear, conexion):
    ana = crear()
    sesion = sesion_de(ana)
    ana.activo = False
    UsuarioRepositorio(conexion).actualizar_perfil(ana)
    conexion.commit()

    with pytest.raises(SesionInvalidaError):
        autorizador.exigir(sesion, Permiso.DOCUMENTO_CONSULTAR)


def test_un_usuario_inexistente_es_sesion_invalida(autorizador):
    fantasma = SesionUsuario(999, "fantasma", "Nadie", Rol.SISTEMAS, False)
    with pytest.raises(SesionInvalidaError):
        autorizador.exigir(fantasma, Permiso.DOCUMENTO_CONSULTAR)


@pytest.mark.parametrize("permiso", list(Permiso))
def test_con_clave_temporal_pendiente_no_se_puede_hacer_nada(autorizador, crear, permiso):
    ana = crear(rol=Rol.SISTEMAS, debe_cambiar_clave=True)
    with pytest.raises(ClaveTemporalPendienteError):
        autorizador.exigir(sesion_de(ana), permiso)


def test_la_clave_temporal_se_lee_de_la_base_no_de_la_sesion(autorizador, crear):
    ana = crear(debe_cambiar_clave=True)
    sesion = sesion_de(ana)  # la sesion dice debe_cambiar_clave=False
    with pytest.raises(ClaveTemporalPendienteError):
        autorizador.exigir(sesion, Permiso.DOCUMENTO_CONSULTAR)


def test_los_errores_de_autorizacion_comparten_una_base():
    assert issubclass(PermisoDenegadoError, AutorizacionError)
    assert issubclass(ClaveTemporalPendienteError, AutorizacionError)
