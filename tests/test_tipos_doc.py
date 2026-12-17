import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.errores import RegistroDuplicadoError, RegistroNoEncontradoError
from registerdoc.repositories.tipo_doc_repositorio import TipoDocRepositorio
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.services.errores import (
    ClaveTemporalPendienteError,
    OperacionNoPermitidaError,
    SesionInvalidaError,
)
from registerdoc.services.tipos_doc import ServicioTiposDoc


@pytest.fixture
def conexion():
    return abrir_base_datos()


@pytest.fixture
def servicio(conexion):
    return ServicioTiposDoc(conexion)


@pytest.fixture
def crear_sesion(conexion):
    def _crear(rol=Rol.REGISTRADOR, username=None, **datos):
        datos.setdefault("debe_cambiar_clave", False)
        usuario = Usuario(username or rol.name.lower(), "Nombre", rol, "hash", "sal", **datos)
        creado = UsuarioRepositorio(conexion).crear(usuario)
        conexion.commit()
        return SesionUsuario(creado.id, creado.username, creado.nombre_completo, rol, False)

    return _crear


def nombres(conexion, **filtros):
    return [t.nombre for t in TipoDocRepositorio(conexion).listar(**filtros)]


@pytest.mark.parametrize("rol", list(Rol))
def test_los_tres_roles_pueden_listar_crear_renombrar_y_desactivar(
    servicio, crear_sesion, conexion, rol
):
    sesion = crear_sesion(rol)

    assert [t.nombre for t in servicio.listar(sesion)] == ["Informe", "Oficio"]

    carta = servicio.crear(sesion, "Carta")
    assert carta.id is not None and carta.activo is True

    renombrado = servicio.renombrar(sesion, carta.id, "Carta Notarial")
    assert renombrado.nombre == "Carta Notarial"

    desactivado = servicio.establecer_activo(sesion, carta.id, False)
    assert desactivado.activo is False
    assert "Carta Notarial" not in nombres(conexion, solo_activos=True)

    reactivado = servicio.establecer_activo(sesion, carta.id, True)
    assert reactivado.activo is True
    assert "Carta Notarial" in nombres(conexion, solo_activos=True)


def test_listar_solo_activos(servicio, crear_sesion):
    sesion = crear_sesion()
    informe = next(t for t in servicio.listar(sesion) if t.nombre == "Informe")
    servicio.establecer_activo(sesion, informe.id, False)

    assert [t.nombre for t in servicio.listar(sesion, solo_activos=True)] == ["Oficio"]
    assert len(servicio.listar(sesion)) == 2


def tipo_llamado(servicio, sesion, nombre):
    return next(t for t in servicio.listar(sesion) if t.nombre == nombre)


def test_desactivar_el_ultimo_tipo_activo_falla_y_no_cambia_nada(servicio, crear_sesion, conexion):
    sesion = crear_sesion()
    servicio.establecer_activo(sesion, tipo_llamado(servicio, sesion, "Informe").id, False)
    oficio = tipo_llamado(servicio, sesion, "Oficio")

    with pytest.raises(OperacionNoPermitidaError, match="al menos un tipo"):
        servicio.establecer_activo(sesion, oficio.id, False)

    assert nombres(conexion, solo_activos=True) == ["Oficio"]


def test_desactivar_un_tipo_cuando_queda_otro_activo_funciona(servicio, crear_sesion, conexion):
    sesion = crear_sesion()
    informe = tipo_llamado(servicio, sesion, "Informe")

    assert servicio.establecer_activo(sesion, informe.id, False).activo is False
    assert nombres(conexion, solo_activos=True) == ["Oficio"]


def test_reactivar_siempre_funciona(servicio, crear_sesion, conexion):
    sesion = crear_sesion()
    informe = tipo_llamado(servicio, sesion, "Informe")
    oficio = tipo_llamado(servicio, sesion, "Oficio")
    servicio.establecer_activo(sesion, informe.id, False)

    # Reactivar uno ya activo tampoco se bloquea.
    assert servicio.establecer_activo(sesion, oficio.id, True).activo is True
    assert servicio.establecer_activo(sesion, informe.id, True).activo is True
    assert nombres(conexion, solo_activos=True) == ["Informe", "Oficio"]


def test_desactivar_un_tipo_ya_inactivo_no_cambia_nada(servicio, crear_sesion, conexion):
    sesion = crear_sesion()
    informe = tipo_llamado(servicio, sesion, "Informe")
    servicio.establecer_activo(sesion, informe.id, False)

    assert servicio.establecer_activo(sesion, informe.id, False).activo is False
    assert nombres(conexion) == ["Informe", "Oficio"]
    assert nombres(conexion, solo_activos=True) == ["Oficio"]


def test_crear_con_nombre_repetido_falla_y_no_cambia_nada(servicio, crear_sesion, conexion):
    sesion = crear_sesion()
    with pytest.raises(RegistroDuplicadoError):
        servicio.crear(sesion, "oficio")
    assert nombres(conexion) == ["Informe", "Oficio"]


def test_renombrar_a_un_nombre_existente_falla_y_no_cambia_nada(servicio, crear_sesion, conexion):
    sesion = crear_sesion()
    informe = next(t for t in servicio.listar(sesion) if t.nombre == "Informe")
    with pytest.raises(RegistroDuplicadoError):
        servicio.renombrar(sesion, informe.id, "Oficio")
    assert nombres(conexion) == ["Informe", "Oficio"]


def test_renombrar_solo_cambiando_mayusculas_es_valido(servicio, crear_sesion):
    sesion = crear_sesion()
    oficio = next(t for t in servicio.listar(sesion) if t.nombre == "Oficio")
    assert servicio.renombrar(sesion, oficio.id, "OFICIO").nombre == "OFICIO"


@pytest.mark.parametrize("nombre", ["", "   ", "x" * 51])
def test_un_nombre_invalido_se_rechaza_y_no_cambia_nada(servicio, crear_sesion, conexion, nombre):
    sesion = crear_sesion()
    oficio = next(t for t in servicio.listar(sesion) if t.nombre == "Oficio")
    with pytest.raises(ValueError):
        servicio.crear(sesion, nombre)
    with pytest.raises(ValueError):
        servicio.renombrar(sesion, oficio.id, nombre)
    assert nombres(conexion) == ["Informe", "Oficio"]


def test_un_tipo_inexistente_da_error(servicio, crear_sesion):
    sesion = crear_sesion()
    with pytest.raises(RegistroNoEncontradoError):
        servicio.renombrar(sesion, 999, "Otro")
    with pytest.raises(RegistroNoEncontradoError):
        servicio.establecer_activo(sesion, 999, False)


def test_el_servicio_no_ofrece_eliminar():
    publicos = {n for n in dir(ServicioTiposDoc) if not n.startswith("_")}
    assert publicos == {"listar", "crear", "renombrar", "establecer_activo"}


def test_sin_permiso_de_sesion_valida_no_se_hace_nada(servicio, crear_sesion, conexion):
    fantasma = SesionUsuario(999, "fantasma", "Nadie", Rol.SISTEMAS, False)
    for accion in (
        lambda: servicio.listar(fantasma),
        lambda: servicio.crear(fantasma, "Carta"),
        lambda: servicio.renombrar(fantasma, 1, "Otro"),
        lambda: servicio.establecer_activo(fantasma, 1, False),
    ):
        with pytest.raises(SesionInvalidaError):
            accion()
    assert nombres(conexion) == ["Informe", "Oficio"]


def test_con_clave_temporal_pendiente_no_se_puede_usar_el_catalogo(
    servicio, crear_sesion, conexion
):
    sesion = crear_sesion(Rol.SISTEMAS, debe_cambiar_clave=True)
    with pytest.raises(ClaveTemporalPendienteError):
        servicio.listar(sesion)
    with pytest.raises(ClaveTemporalPendienteError):
        servicio.crear(sesion, "Carta")
    assert nombres(conexion) == ["Informe", "Oficio"]


def test_los_cambios_se_guardan_de_verdad_en_el_archivo(tmp_path):
    ruta = tmp_path / "datos.db"
    conexion = abrir_base_datos(ruta)
    usuario = Usuario("ana", "Ana", Rol.REGISTRADOR, "hash", "sal", debe_cambiar_clave=False)
    creado = UsuarioRepositorio(conexion).crear(usuario)
    conexion.commit()
    sesion = SesionUsuario(creado.id, "ana", "Ana", Rol.REGISTRADOR, False)
    ServicioTiposDoc(conexion).crear(sesion, "Carta")
    conexion.close()

    reabierta = abrir_base_datos(ruta)
    assert nombres(reabierta) == ["Carta", "Informe", "Oficio"]
    reabierta.close()
