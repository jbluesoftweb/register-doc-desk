import sqlite3

from registerdoc import arranque
from registerdoc.db.migraciones import version_esperada


def test_prepara_la_base_creando_la_carpeta_y_dejandola_migrada(tmp_path):
    ruta = tmp_path / "carpeta" / "nueva" / "datos.db"

    conexion = arranque.preparar_base_datos(ruta)

    assert ruta.is_file()
    assert conexion.execute("PRAGMA user_version").fetchone()[0] == version_esperada()
    assert conexion.execute("SELECT COUNT(*) FROM tipo_doc").fetchone()[0] == 2
    conexion.close()


def test_abrirla_otra_vez_conserva_los_datos(tmp_path):
    ruta = tmp_path / "datos.db"
    primera = arranque.preparar_base_datos(ruta)
    primera.execute("INSERT INTO tipo_doc (nombre) VALUES ('Carta')")
    primera.commit()
    primera.close()

    segunda = arranque.preparar_base_datos(ruta)

    assert segunda.execute("SELECT COUNT(*) FROM tipo_doc").fetchone()[0] == 3
    segunda.close()


def test_sin_ruta_usa_la_ubicacion_configurada(tmp_path, monkeypatch):
    ruta = tmp_path / "RegisterDocDesk" / "registerdoc.db"
    monkeypatch.setattr(arranque, "ruta_base_datos", lambda: ruta)

    conexion = arranque.preparar_base_datos()

    assert ruta.is_file()
    assert isinstance(conexion, sqlite3.Connection)
    conexion.close()
