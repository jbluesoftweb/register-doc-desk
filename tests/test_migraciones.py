import sqlite3

import pytest

from registerdoc.db.conexion import conectar
from registerdoc.db.esquema import crear_esquema
from registerdoc.db.migraciones import (
    MIGRACIONES,
    VersionNoSoportadaError,
    abrir_base_datos,
    migrar,
    version_actual,
    version_esperada,
)


def nombres_de_tablas(conexion):
    filas = conexion.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    return {fila["name"] for fila in filas}


def test_una_base_nueva_empieza_en_la_version_cero():
    assert version_actual(conectar()) == 0


def test_la_version_esperada_es_la_cantidad_de_migraciones():
    assert version_esperada() == len(MIGRACIONES) == 2


def test_migrar_crea_el_esquema_y_sube_la_version():
    conexion = conectar()
    assert migrar(conexion) == 2
    assert version_actual(conexion) == 2
    assert nombres_de_tablas(conexion) == {
        "rol",
        "usuario",
        "tipo_doc",
        "registro_doc",
        "bitacora_acceso",
    }


def test_migrar_dos_veces_no_falla_ni_borra_datos():
    conexion = conectar()
    migrar(conexion)
    conexion.execute("INSERT INTO tipo_doc (nombre) VALUES ('Carta')")
    conexion.commit()

    assert migrar(conexion) == 2
    assert conexion.execute("SELECT COUNT(*) FROM tipo_doc").fetchone()[0] == 3


def test_una_base_de_la_version_uno_se_actualiza_a_la_dos_sin_perder_datos():
    conexion = conectar()
    crear_esquema(conexion)
    conexion.execute("PRAGMA user_version = 1")

    assert migrar(conexion) == 2
    assert version_actual(conexion) == 2
    assert conexion.execute("SELECT COUNT(*) FROM rol").fetchone()[0] == 3


def test_una_base_de_version_futura_se_rechaza_sin_tocarla():
    conexion = conectar()
    conexion.execute("PRAGMA user_version = 99")
    with pytest.raises(VersionNoSoportadaError):
        migrar(conexion)
    assert version_actual(conexion) == 99
    assert nombres_de_tablas(conexion) == set()


def test_si_la_migracion_falla_no_queda_nada_a_medias():
    conexion = conectar()
    conexion.execute("CREATE TABLE usuario (id INTEGER)")
    conexion.commit()

    with pytest.raises(sqlite3.OperationalError):
        migrar(conexion)

    assert version_actual(conexion) == 0
    assert nombres_de_tablas(conexion) == {"usuario"}


def test_abrir_base_datos_crea_persiste_y_reabre(tmp_path):
    ruta = tmp_path / "datos" / "registro.db"

    primera = abrir_base_datos(ruta)
    primera.execute("INSERT INTO tipo_doc (nombre) VALUES ('Carta')")
    primera.commit()
    primera.close()

    segunda = abrir_base_datos(ruta)
    assert version_actual(segunda) == 2
    nombres = {fila["nombre"] for fila in segunda.execute("SELECT nombre FROM tipo_doc")}
    assert nombres == {"Oficio", "Informe", "Carta"}
    segunda.close()


def test_abrir_base_datos_deja_las_protecciones_activas():
    conexion = abrir_base_datos()
    assert conexion.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_abrir_base_datos_cierra_la_conexion_si_falla(tmp_path):
    ruta = tmp_path / "futura.db"
    existente = conectar(ruta)
    existente.execute("PRAGMA user_version = 99")
    existente.close()

    with pytest.raises(VersionNoSoportadaError):
        abrir_base_datos(ruta)
    # En Windows un archivo con la conexion abierta no se puede borrar:
    # si unlink() funciona, la conexion se cerro correctamente.
    ruta.unlink()
    assert not ruta.exists()
