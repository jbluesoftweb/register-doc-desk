import logging

import pytest

from registerdoc.registro import NOMBRE_ARCHIVO_REGISTRO, configurar_registro


@pytest.fixture
def manejador(tmp_path):
    manejador = configurar_registro(tmp_path / "datos")
    yield manejador
    logging.getLogger("registerdoc").removeHandler(manejador)
    manejador.close()


def test_crea_la_carpeta_y_guarda_los_mensajes_de_la_aplicacion(tmp_path, manejador):
    logging.getLogger("registerdoc.ui.prueba").error("Error inesperado de prueba")
    manejador.flush()

    texto = (tmp_path / "datos" / NOMBRE_ARCHIVO_REGISTRO).read_text(encoding="utf-8")
    assert "ERROR registerdoc.ui.prueba: Error inesperado de prueba" in texto


def test_guarda_el_detalle_tecnico_de_una_excepcion(tmp_path, manejador):
    try:
        raise RuntimeError("falla de prueba")
    except RuntimeError as error:
        logging.getLogger("registerdoc").error("Error inesperado", exc_info=error)
    manejador.flush()

    texto = (tmp_path / "datos" / NOMBRE_ARCHIVO_REGISTRO).read_text(encoding="utf-8")
    assert "Traceback" in texto and "RuntimeError: falla de prueba" in texto
