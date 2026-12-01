import sqlite3
from pathlib import Path

import pytest

from registerdoc import config
from registerdoc.db.conexion import conectar


def test_las_claves_foraneas_estan_activadas():
    conexion = conectar()
    assert conexion.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_el_esquema_no_es_de_confianza():
    conexion = conectar()
    assert conexion.execute("PRAGMA trusted_schema").fetchone()[0] == 0


def test_las_filas_se_leen_por_nombre_de_columna():
    conexion = conectar()
    fila = conexion.execute("SELECT 7 AS numero, 'hola' AS texto").fetchone()
    assert fila["numero"] == 7
    assert fila["texto"] == "hola"


def test_la_base_rechaza_una_clave_foranea_inexistente():
    conexion = conectar()
    conexion.execute("CREATE TABLE padre (id INTEGER PRIMARY KEY)")
    conexion.execute(
        "CREATE TABLE hijo (id INTEGER PRIMARY KEY, padre_id INTEGER NOT NULL REFERENCES padre(id))"
    )
    with pytest.raises(sqlite3.IntegrityError):
        conexion.execute("INSERT INTO hijo (padre_id) VALUES (?)", (999,))


def test_conectar_crea_la_carpeta_y_el_archivo(tmp_path):
    ruta = tmp_path / "datos" / "prueba.db"
    conexion = conectar(ruta)
    conexion.execute("CREATE TABLE t (id INTEGER)")
    conexion.commit()
    conexion.close()
    assert ruta.parent.is_dir()
    assert ruta.is_file()


def test_la_carpeta_de_datos_usa_localappdata(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert config.carpeta_datos() == tmp_path / config.NOMBRE_APP
    assert config.ruta_base_datos() == tmp_path / config.NOMBRE_APP / config.NOMBRE_ARCHIVO_BD


def test_sin_localappdata_se_usa_la_carpeta_del_usuario(monkeypatch, tmp_path):
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert config.carpeta_datos() == tmp_path / ".registerdocdesk"
