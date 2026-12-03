import sqlite3

import pytest

from registerdoc.domain.politica_clave import ClaveInvalidaError
from registerdoc.repositories.errores import RegistroDuplicadoError, RegistroNoEncontradoError
from registerdoc.services.errores import (
    ClaveActualIncorrectaError,
    ConfiguracionYaRealizadaError,
    CuentaBloqueadaError,
    OperacionNoPermitidaError,
    PermisoDenegadoError,
)
from registerdoc.ui.errores import MENSAJE_INESPERADO, describir_error


@pytest.mark.parametrize(
    "error",
    [
        ValueError("El indicativo es obligatorio"),
        PermisoDenegadoError(),
        CuentaBloqueadaError(7),
        ClaveActualIncorrectaError(),
        ConfiguracionYaRealizadaError(),
        OperacionNoPermitidaError("No puede desactivarse a si mismo."),
        RegistroDuplicadoError("Ya existe el tipo 'Oficio'."),
        RegistroNoEncontradoError("No existe el documento con id 9."),
    ],
)
def test_los_errores_esperados_muestran_su_propio_mensaje(error):
    mensaje = describir_error(error)
    assert mensaje.texto == str(error)
    assert mensaje.inesperado is False


def test_una_clave_invalida_lista_cada_problema():
    mensaje = describir_error(ClaveInvalidaError(["Es muy corta.", "Es muy comun."]))
    assert mensaje.texto == "La clave no cumple las reglas:\n• Es muy corta.\n• Es muy comun."
    assert mensaje.inesperado is False


@pytest.mark.parametrize(
    "error",
    [
        RuntimeError("detalle tecnico: SELECT * FROM usuario"),
        sqlite3.OperationalError("database is locked"),
        KeyError("secreto"),
        TypeError("x"),
        ValueError(""),  # un error esperado pero sin mensaje util tampoco se muestra vacio
    ],
)
def test_cualquier_otro_error_muestra_un_aviso_generico_sin_detalles(error):
    mensaje = describir_error(error)
    assert mensaje.texto == MENSAJE_INESPERADO
    assert mensaje.inesperado is True
    assert "SELECT" not in mensaje.texto and "locked" not in mensaje.texto
