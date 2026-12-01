import sqlite3

import pytest

from registerdoc.db.conexion import conectar
from registerdoc.db.esquema import crear_esquema

INSERTAR_DOC = """
INSERT INTO registro_doc (
    tipo_doc_id, indicativo, fecha_doc, asunto, asunto_busqueda, folio,
    anulado, anulado_por, anulado_en, motivo_anulacion, creado_por, creado_en
) VALUES (
    :tipo_doc_id, :indicativo, :fecha_doc, :asunto, :asunto_busqueda, :folio,
    :anulado, :anulado_por, :anulado_en, :motivo_anulacion, :creado_por, :creado_en
)
"""


@pytest.fixture
def bd():
    conexion = conectar()
    crear_esquema(conexion)
    conexion.execute(
        "INSERT INTO rol (id, nombre) VALUES (1, 'REGISTRADOR'), (2, 'ADMIN'), (3, 'SISTEMAS')"
    )
    conexion.execute(
        "INSERT INTO usuario (username, nombre_completo, password_hash, password_salt, rol_id) "
        "VALUES ('ana', 'Ana Perez', 'hash', 'sal', 1)"
    )
    conexion.execute("INSERT INTO tipo_doc (nombre) VALUES ('Oficio')")
    conexion.commit()
    return conexion


def insertar_doc(bd, **cambios):
    datos = {
        "tipo_doc_id": 1,
        "indicativo": "OF-001",
        "fecha_doc": "2026-11-01",
        "asunto": "Solicitud",
        "asunto_busqueda": "solicitud",
        "folio": "",
        "anulado": 0,
        "anulado_por": None,
        "anulado_en": None,
        "motivo_anulacion": None,
        "creado_por": 1,
        "creado_en": "2026-11-30T10:00:00",
    }
    datos.update(cambios)
    return bd.execute(INSERTAR_DOC, datos)


def test_se_crean_las_cinco_tablas(bd):
    filas = bd.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    assert {fila["name"] for fila in filas} == {
        "rol",
        "usuario",
        "tipo_doc",
        "registro_doc",
        "bitacora_acceso",
    }


def test_se_crean_los_indices(bd):
    filas = bd.execute("SELECT name FROM sqlite_master WHERE type = 'index'").fetchall()
    nombres = {fila["name"] for fila in filas}
    assert {
        "idx_registro_doc_fecha",
        "idx_registro_doc_anio",
        "idx_registro_doc_tipo",
        "idx_bitacora_acceso_fecha",
    } <= nombres


def test_un_documento_valido_se_guarda_y_calcula_el_anio(bd):
    insertar_doc(bd)
    fila = bd.execute("SELECT anio, folio, anulado FROM registro_doc").fetchone()
    assert (fila["anio"], fila["folio"], fila["anulado"]) == (2026, "", 0)


def test_el_anio_se_recalcula_al_editar_la_fecha(bd):
    insertar_doc(bd)
    bd.execute("UPDATE registro_doc SET fecha_doc = ? WHERE id = 1", ("2024-03-15",))
    assert bd.execute("SELECT anio FROM registro_doc").fetchone()["anio"] == 2024


def test_el_indicativo_se_puede_repetir(bd):
    insertar_doc(bd)
    insertar_doc(bd)
    assert bd.execute("SELECT COUNT(*) FROM registro_doc").fetchone()[0] == 2


@pytest.mark.parametrize("fecha", ["2026-02-30", "2026-1-5", "hola", "", "2026-11-01 10:00"])
def test_fecha_invalida_se_rechaza(bd, fecha):
    with pytest.raises(sqlite3.IntegrityError):
        insertar_doc(bd, fecha_doc=fecha)


def test_tipo_doc_inexistente_se_rechaza(bd):
    with pytest.raises(sqlite3.IntegrityError):
        insertar_doc(bd, tipo_doc_id=99)


def test_usuario_creador_inexistente_se_rechaza(bd):
    with pytest.raises(sqlite3.IntegrityError):
        insertar_doc(bd, creado_por=99)


@pytest.mark.parametrize(
    "cambios",
    [{"indicativo": ""}, {"asunto": ""}, {"asunto": "x" * 2001}, {"folio": "x" * 101}],
)
def test_textos_fuera_de_limite_se_rechazan(bd, cambios):
    with pytest.raises(sqlite3.IntegrityError):
        insertar_doc(bd, **cambios)


def test_un_documento_anulado_completo_se_guarda(bd):
    insertar_doc(
        bd,
        anulado=1,
        anulado_por=1,
        anulado_en="2026-11-30T11:00:00",
        motivo_anulacion="Error de digitacion",
    )
    assert bd.execute("SELECT anulado FROM registro_doc").fetchone()["anulado"] == 1


@pytest.mark.parametrize(
    "cambios",
    [
        {"anulado": 1},
        {"anulado": 1, "anulado_por": 1, "anulado_en": "2026-11-30T11:00:00"},
        {"anulado": 1, "anulado_por": 1, "anulado_en": "x", "motivo_anulacion": "mal"},
        {"anulado": 0, "motivo_anulacion": "Sin anular"},
        {"anulado": 2},
    ],
)
def test_anulacion_incoherente_se_rechaza(bd, cambios):
    with pytest.raises(sqlite3.IntegrityError):
        insertar_doc(bd, **cambios)


def test_el_nombre_del_tipo_es_unico_sin_importar_mayusculas(bd):
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("INSERT INTO tipo_doc (nombre) VALUES ('OFICIO')")


def test_el_username_es_unico(bd):
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute(
            "INSERT INTO usuario (username, nombre_completo, password_hash, password_salt, rol_id) "
            "VALUES ('ana', 'Otra Ana', 'hash', 'sal', 1)"
        )


def test_los_indicadores_solo_admiten_cero_o_uno(bd):
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute("UPDATE usuario SET activo = 2 WHERE id = 1")


@pytest.mark.parametrize("tabla", ["rol", "usuario", "tipo_doc", "registro_doc"])
def test_no_se_puede_eliminar(bd, tabla):
    insertar_doc(bd)
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute(f"DELETE FROM {tabla}")  # noqa: S608 - nombre fijo de la lista de pruebas


def test_la_bitacora_acepta_eventos_validos_y_usuario_desconocido(bd):
    bd.execute(
        "INSERT INTO bitacora_acceso (usuario_id, username_intentado, evento, fecha_hora) "
        "VALUES (NULL, 'intruso', 'LOGIN_FALLIDO', '2026-11-30T10:00:00')"
    )
    assert bd.execute("SELECT COUNT(*) FROM bitacora_acceso").fetchone()[0] == 1


def test_la_bitacora_rechaza_eventos_desconocidos(bd):
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute(
            "INSERT INTO bitacora_acceso (username_intentado, evento, fecha_hora) "
            "VALUES ('ana', 'HACKEO', '2026-11-30T10:00:00')"
        )


@pytest.mark.parametrize(
    "sentencia",
    ["DELETE FROM bitacora_acceso", "UPDATE bitacora_acceso SET evento = 'LOGOUT'"],
)
def test_la_bitacora_no_se_modifica_ni_se_elimina(bd, sentencia):
    bd.execute(
        "INSERT INTO bitacora_acceso (usuario_id, username_intentado, evento, fecha_hora) "
        "VALUES (1, 'ana', 'LOGIN_OK', '2026-11-30T10:00:00')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        bd.execute(sentencia)
