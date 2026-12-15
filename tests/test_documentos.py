from datetime import date, datetime

import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.documento_repositorio import DocumentoRepositorio, FiltroDocumentos
from registerdoc.repositories.errores import RegistroNoEncontradoError
from registerdoc.repositories.tipo_doc_repositorio import TipoDocRepositorio
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio
from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.services.documentos import DetalleDocumento, ServicioDocumentos
from registerdoc.services.errores import (
    ClaveTemporalPendienteError,
    PermisoDenegadoError,
    SesionInvalidaError,
)

AHORA = datetime(2026, 12, 3, 10, 0, 0)
OFICIO, INFORME = 1, 2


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
        nombre = datos.pop("nombre_completo", "Nombre")
        usuario = Usuario(rol.name.lower(), nombre, rol, "hash", "sal", **datos)
        creado = UsuarioRepositorio(conexion).crear(usuario)
        conexion.commit()
        return SesionUsuario(creado.id, creado.username, creado.nombre_completo, rol, False)

    return _crear


@pytest.fixture
def registrador(crear_sesion):
    return crear_sesion(Rol.REGISTRADOR)


@pytest.fixture
def admin(crear_sesion):
    return crear_sesion(Rol.ADMIN)


def registrar(servicio, sesion, **cambios):
    datos = {
        "tipo_doc_id": OFICIO,
        "indicativo": "OF-001-2026",
        "fecha_doc": date(2026, 12, 1),
        "asunto": "Solicitud de materiales",
        "folio": "3",
    }
    datos.update(cambios)
    return servicio.registrar(sesion, **datos)


def contar(conexion):
    return DocumentoRepositorio(conexion).contar()


# --- registrar ---


@pytest.mark.parametrize("rol", list(Rol))
def test_los_tres_roles_pueden_registrar_y_consultar(servicio, crear_sesion, rol):
    sesion = crear_sesion(rol)
    documento = registrar(servicio, sesion)

    assert documento.id is not None
    assert documento.creado_por == sesion.usuario_id
    assert documento.creado_en == AHORA
    assert documento.anulado is False
    assert servicio.obtener(sesion, documento.id) == documento
    assert servicio.buscar(sesion).total == 1


def test_registrar_rechaza_datos_invalidos_y_no_guarda_nada(servicio, registrador, conexion):
    with pytest.raises(ValueError):
        registrar(servicio, registrador, indicativo="   ")
    with pytest.raises(ValueError):
        registrar(servicio, registrador, asunto="")
    assert contar(conexion) == 0


def test_la_fecha_no_puede_ser_futura(servicio, registrador, conexion):
    registrar(servicio, registrador, fecha_doc=date(2026, 12, 3))  # hoy: vale
    with pytest.raises(ValueError, match="posterior a hoy"):
        registrar(servicio, registrador, fecha_doc=date(2026, 12, 4))
    assert contar(conexion) == 1


def test_no_se_registra_con_un_tipo_inexistente_o_desactivado(servicio, registrador, conexion):
    with pytest.raises(ValueError, match="no esta disponible"):
        registrar(servicio, registrador, tipo_doc_id=999)

    tipos = TipoDocRepositorio(conexion)
    informe = tipos.obtener_por_id(INFORME)
    informe.activo = False
    tipos.actualizar(informe)
    conexion.commit()
    with pytest.raises(ValueError, match="no esta disponible"):
        registrar(servicio, registrador, tipo_doc_id=INFORME)
    assert contar(conexion) == 0


# --- buscar y obtener ---


def test_buscar_ordena_por_fecha_y_filtra_por_texto_anio_y_tipo(servicio, registrador):
    registrar(servicio, registrador, asunto="Compra de papel", fecha_doc=date(2025, 5, 1))
    registrar(servicio, registrador, asunto="Compra de tinta", fecha_doc=date(2026, 3, 1))
    registrar(
        servicio,
        registrador,
        asunto="Informe de gestión",
        tipo_doc_id=INFORME,
        fecha_doc=date(2026, 6, 1),
    )

    todos = servicio.buscar(registrador)
    assert [d.fecha_doc.month for d in todos.documentos] == [6, 3, 5]
    assert servicio.buscar(registrador, FiltroDocumentos(texto="COMPRA")).total == 2
    assert servicio.buscar(registrador, FiltroDocumentos(texto="gestion")).total == 1
    assert servicio.buscar(registrador, FiltroDocumentos(anio=2026)).total == 2
    assert servicio.buscar(registrador, FiltroDocumentos(tipo_doc_id=INFORME)).total == 1


def test_buscar_pagina_los_resultados(servicio, registrador):
    for numero in range(5):
        registrar(servicio, registrador, indicativo=f"OF-{numero}")
    primera = servicio.buscar(registrador, pagina=1, tamano=2)
    ultima = servicio.buscar(registrador, pagina=3, tamano=2)
    assert (primera.total, primera.total_paginas, len(primera.documentos)) == (5, 3, 2)
    assert len(ultima.documentos) == 1


def test_obtener_un_documento_inexistente_da_error(servicio, registrador):
    with pytest.raises(RegistroNoEncontradoError):
        servicio.obtener(registrador, 999)


# --- editar ---


def test_registrador_no_puede_editar_ni_anular_y_no_cambia_nada(servicio, registrador, conexion):
    documento = registrar(servicio, registrador)
    with pytest.raises(PermisoDenegadoError):
        servicio.editar(registrador, documento.id, OFICIO, "OTRO", date(2026, 12, 1), "Otro asunto")
    with pytest.raises(PermisoDenegadoError):
        servicio.anular(registrador, documento.id, "Motivo valido")
    with pytest.raises(PermisoDenegadoError):
        servicio.des_anular(registrador, documento.id)
    assert servicio.obtener(registrador, documento.id) == documento


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.SISTEMAS])
def test_admin_y_sistemas_pueden_editar_todo_incluida_la_fecha(
    servicio, registrador, crear_sesion, rol
):
    documento = registrar(servicio, registrador)
    editor = crear_sesion(rol)

    editado = servicio.editar(
        editor, documento.id, INFORME, "INF-009-2026", date(2026, 11, 20), "Asunto nuevo", "9"
    )

    leido = servicio.obtener(editor, documento.id)
    assert leido == editado
    assert (leido.tipo_doc_id, leido.indicativo, leido.fecha_doc) == (
        INFORME,
        "INF-009-2026",
        date(2026, 11, 20),
    )
    assert (leido.asunto, leido.folio) == ("Asunto nuevo", "9")
    assert leido.modificado_por == editor.usuario_id
    assert leido.modificado_en == AHORA
    assert leido.creado_por == registrador.usuario_id  # quien lo creo no cambia


def test_despues_de_editar_la_busqueda_usa_el_asunto_nuevo(servicio, registrador, admin):
    documento = registrar(servicio, registrador, asunto="Texto original")
    servicio.editar(admin, documento.id, OFICIO, "OF-1", date(2026, 12, 1), "Texto renovado")
    assert servicio.buscar(admin, FiltroDocumentos(texto="original")).total == 0
    assert servicio.buscar(admin, FiltroDocumentos(texto="renovado")).total == 1


def test_editar_rechaza_datos_invalidos_y_no_cambia_nada(servicio, registrador, admin):
    documento = registrar(servicio, registrador)
    with pytest.raises(ValueError):
        servicio.editar(admin, documento.id, OFICIO, "  ", date(2026, 12, 1), "Asunto")
    with pytest.raises(ValueError, match="posterior a hoy"):
        servicio.editar(admin, documento.id, OFICIO, "OF-1", date(2027, 1, 1), "Asunto")
    assert servicio.obtener(admin, documento.id) == documento


def test_editar_no_permite_pasarse_a_un_tipo_desactivado_pero_si_conservarlo(
    servicio, registrador, admin, conexion
):
    documento = registrar(servicio, registrador, tipo_doc_id=OFICIO)
    tipos = TipoDocRepositorio(conexion)
    for id_tipo in (OFICIO, INFORME):
        tipo = tipos.obtener_por_id(id_tipo)
        tipo.activo = False
        tipos.actualizar(tipo)
    conexion.commit()

    with pytest.raises(ValueError, match="no esta disponible"):
        servicio.editar(admin, documento.id, INFORME, "OF-1", date(2026, 12, 1), "Asunto")
    conservado = servicio.editar(admin, documento.id, OFICIO, "OF-1", date(2026, 12, 1), "Nuevo")
    assert conservado.tipo_doc_id == OFICIO


def test_un_documento_anulado_no_se_puede_editar(servicio, registrador, admin):
    documento = registrar(servicio, registrador)
    servicio.anular(admin, documento.id, "Emitido por error")
    with pytest.raises(ValueError, match="anulado"):
        servicio.editar(admin, documento.id, OFICIO, "OF-1", date(2026, 12, 1), "Asunto")


def test_editar_un_documento_inexistente_da_error(servicio, admin):
    with pytest.raises(RegistroNoEncontradoError):
        servicio.editar(admin, 999, OFICIO, "OF-1", date(2026, 12, 1), "Asunto")


# --- anular y des-anular ---


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.SISTEMAS])
def test_admin_y_sistemas_anulan_y_des_anulan(servicio, registrador, crear_sesion, rol):
    documento = registrar(servicio, registrador)
    actor = crear_sesion(rol)

    anulado = servicio.anular(actor, documento.id, "  Emitido por error  ")
    leido = servicio.obtener(actor, documento.id)
    assert leido == anulado
    assert leido.anulado is True
    assert leido.motivo_anulacion == "Emitido por error"
    assert (leido.anulado_por, leido.anulado_en) == (actor.usuario_id, AHORA)
    assert leido.modificado_por == actor.usuario_id

    restaurado = servicio.des_anular(actor, documento.id)
    leido = servicio.obtener(actor, documento.id)
    assert leido == restaurado
    assert leido.anulado is False
    assert (leido.anulado_por, leido.anulado_en, leido.motivo_anulacion) == (None, None, None)


def test_los_anulados_siguen_apareciendo_en_las_busquedas(servicio, registrador, admin):
    documento = registrar(servicio, registrador)
    servicio.anular(admin, documento.id, "Emitido por error")
    pagina = servicio.buscar(registrador)
    assert pagina.total == 1
    assert pagina.documentos[0].anulado is True


def test_anular_exige_un_motivo_valido_y_no_se_anula_dos_veces(servicio, registrador, admin):
    documento = registrar(servicio, registrador)
    for motivo in ("", "    ", "abc", "x" * 501):
        with pytest.raises(ValueError):
            servicio.anular(admin, documento.id, motivo)
    assert servicio.obtener(admin, documento.id).anulado is False

    servicio.anular(admin, documento.id, "Emitido por error")
    with pytest.raises(ValueError, match="ya esta anulado"):
        servicio.anular(admin, documento.id, "Otro motivo valido")


def test_des_anular_un_documento_vigente_da_error(servicio, registrador, admin):
    documento = registrar(servicio, registrador)
    with pytest.raises(ValueError, match="no esta anulado"):
        servicio.des_anular(admin, documento.id)


def test_anular_un_documento_inexistente_da_error(servicio, admin):
    with pytest.raises(RegistroNoEncontradoError):
        servicio.anular(admin, 999, "Motivo valido")
    with pytest.raises(RegistroNoEncontradoError):
        servicio.des_anular(admin, 999)


# --- detalle ---


@pytest.mark.parametrize("rol", list(Rol))
def test_los_tres_roles_ven_el_detalle_con_el_nombre_de_quien_registro(servicio, crear_sesion, rol):
    autor = crear_sesion(rol, nombre_completo="Ana Perez")
    documento = registrar(servicio, autor)

    detalle = servicio.detalle(autor, documento.id)

    assert detalle == DetalleDocumento(
        documento=documento,
        tipo_nombre="Oficio",
        registrado_por="Ana Perez",
        modificado_por=None,  # nunca se modifico
        anulado_por=None,
    )


def test_registrador_ve_quien_modifico_y_quien_anulo(servicio, crear_sesion):
    registrador = crear_sesion(Rol.REGISTRADOR, nombre_completo="Ana Perez")
    admin = crear_sesion(Rol.ADMIN, nombre_completo="Beto Rios")
    sistemas = crear_sesion(Rol.SISTEMAS, nombre_completo="Carla Diaz")
    documento = registrar(servicio, registrador)
    servicio.editar(
        admin, documento.id, OFICIO, "OF-001-2026", date(2026, 12, 1), "Asunto corregido"
    )
    servicio.anular(sistemas, documento.id, "Emitido por error")

    detalle = servicio.detalle(registrador, documento.id)

    assert detalle.registrado_por == "Ana Perez"
    assert detalle.anulado_por == "Carla Diaz"
    assert detalle.modificado_por == "Carla Diaz"  # anular tambien cuenta como modificacion
    assert detalle.documento.anulado is True
    assert detalle.documento.motivo_anulacion == "Emitido por error"
    assert detalle.documento.anulado_en == AHORA
    assert detalle.documento.asunto == "Asunto corregido"


def test_detalle_con_un_usuario_o_tipo_que_ya_no_existe_da_none(servicio, registrador, conexion):
    documento = registrar(servicio, registrador)
    # Simula datos antiguos o dañados: se apagan las llaves foraneas solo en esta prueba.
    conexion.execute("PRAGMA foreign_keys = OFF")
    conexion.execute(
        "UPDATE registro_doc SET creado_por = 999, tipo_doc_id = 999 WHERE id = ?", (documento.id,)
    )
    conexion.commit()

    detalle = servicio.detalle(registrador, documento.id)

    assert detalle.registrado_por is None
    assert detalle.tipo_nombre is None


def test_detalle_de_un_documento_inexistente_da_error(servicio, registrador):
    with pytest.raises(RegistroNoEncontradoError):
        servicio.detalle(registrador, 999)


def test_detalle_no_modifica_nada(servicio, registrador, admin, conexion):
    documento = registrar(servicio, registrador)
    servicio.anular(admin, documento.id, "Emitido por error")
    cambios_antes = conexion.total_changes

    servicio.detalle(registrador, documento.id)
    servicio.detalle(admin, documento.id)

    assert conexion.total_changes == cambios_antes
    assert conexion.in_transaction is False  # tampoco deja una transaccion abierta


def test_detalle_con_sesion_invalida_o_clave_temporal_da_error(servicio, registrador, crear_sesion):
    documento = registrar(servicio, registrador)
    fantasma = SesionUsuario(999, "fantasma", "Nadie", Rol.SISTEMAS, False)
    with pytest.raises(SesionInvalidaError):
        servicio.detalle(fantasma, documento.id)
    temporal = crear_sesion(Rol.SISTEMAS, debe_cambiar_clave=True)
    with pytest.raises(ClaveTemporalPendienteError):
        servicio.detalle(temporal, documento.id)


def test_detalle_de_un_usuario_desactivado_da_sesion_invalida(servicio, crear_sesion):
    autor = crear_sesion(Rol.ADMIN)
    documento = registrar(servicio, autor)
    otro = crear_sesion(Rol.REGISTRADOR, activo=False)
    with pytest.raises(SesionInvalidaError):
        servicio.detalle(otro, documento.id)


# --- sesion y archivo ---


def test_el_servicio_no_ofrece_eliminar():
    publicos = {n for n in dir(ServicioDocumentos) if not n.startswith("_")}
    assert publicos == {
        "registrar",
        "buscar",
        "resumen",
        "anios",
        "obtener",
        "detalle",
        "editar",
        "anular",
        "des_anular",
    }


def test_con_sesion_invalida_o_clave_temporal_pendiente_no_se_hace_nada(
    servicio, crear_sesion, conexion
):
    fantasma = SesionUsuario(999, "fantasma", "Nadie", Rol.SISTEMAS, False)
    with pytest.raises(SesionInvalidaError):
        registrar(servicio, fantasma)
    temporal = crear_sesion(Rol.SISTEMAS, debe_cambiar_clave=True)
    with pytest.raises(ClaveTemporalPendienteError):
        registrar(servicio, temporal)
    with pytest.raises(ClaveTemporalPendienteError):
        servicio.buscar(temporal)
    assert contar(conexion) == 0


def test_todo_se_guarda_de_verdad_en_el_archivo(tmp_path):
    ruta = tmp_path / "datos.db"
    conexion = abrir_base_datos(ruta)
    usuario = Usuario("ana", "Ana", Rol.ADMIN, "hash", "sal", debe_cambiar_clave=False)
    creado = UsuarioRepositorio(conexion).crear(usuario)
    conexion.commit()
    sesion = SesionUsuario(creado.id, "ana", "Ana", Rol.ADMIN, False)
    servicio = ServicioDocumentos(conexion, reloj=lambda: AHORA)
    documento = registrar(servicio, sesion)
    servicio.anular(sesion, documento.id, "Emitido por error")
    conexion.close()

    reabierta = abrir_base_datos(ruta)
    leido = ServicioDocumentos(reabierta).obtener(sesion, documento.id)
    assert leido.anulado is True
    assert leido.indicativo == "OF-001-2026"
    reabierta.close()
