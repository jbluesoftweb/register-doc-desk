from datetime import date, datetime

import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.documento_repositorio import (
    DocumentoRepositorio,
    ResumenDocumentos,
)
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.services.documentos import ServicioDocumentos
from registerdoc.services.errores import ClaveTemporalPendienteError, SesionInvalidaError

AHORA = datetime(2026, 12, 3, 10, 0, 0)
OFICIO = 1


@pytest.fixture
def conexion():
    return abrir_base_datos()


@pytest.fixture
def servicio(conexion):
    return ServicioDocumentos(conexion, reloj=lambda: AHORA)


@pytest.fixture
def crear_sesion(conexion):
    def _crear(rol, **datos):
        datos.setdefault("debe_cambiar_clave", False)
        usuario = Usuario(rol.name.lower(), "Nombre", rol, "hash", "sal", **datos)
        creado = UsuarioRepositorio(conexion).crear(usuario)
        conexion.commit()
        return SesionUsuario(creado.id, creado.username, creado.nombre_completo, rol, False)

    return _crear


@pytest.fixture
def repo(conexion):
    return DocumentoRepositorio(conexion)


def registrar(servicio, sesion, fecha):
    return servicio.registrar(sesion, OFICIO, "OF-001", fecha, "Solicitud de materiales")


# --- repositorio ---


def test_resumir_una_base_vacia_da_ceros(repo):
    assert repo.resumir(2026) == ResumenDocumentos(total=0, del_anio=0, anulados=0, anio=2026)


def test_resumir_cuenta_total_del_anio_y_anulados(servicio, repo, crear_sesion):
    sistemas = crear_sesion(Rol.SISTEMAS)
    registrar(servicio, sistemas, date(2025, 12, 31))
    registrar(servicio, sistemas, date(2026, 1, 1))
    anulado_de_2026 = registrar(servicio, sistemas, date(2026, 6, 1))
    anulado_de_2025 = registrar(servicio, sistemas, date(2025, 6, 1))
    servicio.anular(sistemas, anulado_de_2026.id, "Emitido por error")
    servicio.anular(sistemas, anulado_de_2025.id, "Emitido por error")

    assert repo.resumir(2026) == ResumenDocumentos(total=4, del_anio=2, anulados=2, anio=2026)
    assert repo.resumir(2025).del_anio == 2
    assert repo.resumir(2030).del_anio == 0


# --- servicio ---


@pytest.mark.parametrize("rol", list(Rol))
def test_los_tres_roles_ven_los_mismos_contadores(servicio, crear_sesion, rol):
    sistemas = crear_sesion(Rol.SISTEMAS)
    registrar(servicio, sistemas, date(2026, 12, 1))
    anulado = registrar(servicio, sistemas, date(2026, 5, 1))
    registrar(servicio, sistemas, date(2025, 5, 1))
    servicio.anular(sistemas, anulado.id, "Emitido por error")

    lector = sistemas if rol is Rol.SISTEMAS else crear_sesion(rol)
    resumen = servicio.resumen(lector)

    assert resumen == ResumenDocumentos(total=3, del_anio=2, anulados=1, anio=2026)


def test_el_anio_del_resumen_sale_del_reloj_del_servicio(conexion, crear_sesion):
    servicio_2027 = ServicioDocumentos(conexion, reloj=lambda: datetime(2027, 1, 2, 8, 0, 0))
    assert servicio_2027.resumen(crear_sesion(Rol.ADMIN)).anio == 2027


def test_resumen_exige_sesion_valida_y_sin_clave_temporal(servicio, crear_sesion):
    fantasma = SesionUsuario(999, "fantasma", "Nadie", Rol.SISTEMAS, False)
    with pytest.raises(SesionInvalidaError):
        servicio.resumen(fantasma)
    temporal = crear_sesion(Rol.SISTEMAS, debe_cambiar_clave=True)
    with pytest.raises(ClaveTemporalPendienteError):
        servicio.resumen(temporal)


# --- anios para el filtro ---


def test_anios_lista_los_anios_con_documentos_del_mas_reciente_al_mas_antiguo(
    servicio, crear_sesion
):
    sistemas = crear_sesion(Rol.SISTEMAS)
    assert servicio.anios(sistemas) == []
    registrar(servicio, sistemas, date(2024, 3, 1))
    registrar(servicio, sistemas, date(2026, 1, 1))
    registrar(servicio, sistemas, date(2026, 6, 1))
    registrar(servicio, sistemas, date(2025, 6, 1))

    assert servicio.anios(sistemas) == [2026, 2025, 2024]


@pytest.mark.parametrize("rol", list(Rol))
def test_los_tres_roles_pueden_ver_los_anios(servicio, crear_sesion, rol):
    assert servicio.anios(crear_sesion(rol)) == []


def test_anios_exige_sesion_valida_y_sin_clave_temporal(servicio, crear_sesion):
    fantasma = SesionUsuario(999, "fantasma", "Nadie", Rol.SISTEMAS, False)
    with pytest.raises(SesionInvalidaError):
        servicio.anios(fantasma)
    temporal = crear_sesion(Rol.SISTEMAS, debe_cambiar_clave=True)
    with pytest.raises(ClaveTemporalPendienteError):
        servicio.anios(temporal)
