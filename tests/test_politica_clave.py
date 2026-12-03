import unicodedata

import pytest

from registerdoc.domain.politica_clave import (
    CLAVE_MAXIMA,
    CLAVE_MINIMA,
    CLAVES_COMUNES,
    ClaveInvalidaError,
    exigir_clave_valida,
    validar_clave,
)


def test_una_clave_buena_no_tiene_problemas():
    assert validar_clave("Tren-azul-47", "felix") == []


def test_los_limites_acordados():
    assert (CLAVE_MINIMA, CLAVE_MAXIMA) == (8, 128)


def test_el_minimo_es_de_8_caracteres():
    assert validar_clave("a1b2c3d", "felix") != []  # 7
    assert validar_clave("a1b2c3d4", "felix") == []  # 8


def test_el_maximo_es_de_128_caracteres():
    assert validar_clave("x9" * 64, "felix") == []  # 128
    problemas = validar_clave("x9" * 64 + "y", "felix")  # 129
    assert any("superar 128" in p for p in problemas)


@pytest.mark.parametrize("clave", ["", "        ", "\t\n  "])
def test_una_clave_vacia_o_de_solo_espacios_da_un_unico_problema(clave):
    problemas = validar_clave(clave, "felix")
    assert len(problemas) == 1
    assert "vacia" in problemas[0]


def test_no_puede_ser_igual_al_usuario_ignorando_mayusculas_y_espacios():
    assert validar_clave("FelixPerez", "felixperez") != []
    assert validar_clave("felixperez", "  FELIXPEREZ ") != []
    assert validar_clave("felixperez-2026", "felixperez") == []


def test_el_largo_se_cuenta_en_caracteres_normalizados():
    corta_compuesta = unicodedata.normalize("NFC", "mañana1")  # 7 caracteres
    corta_descompuesta = unicodedata.normalize("NFD", "mañana1")  # 9 si se cuentan sus partes
    assert validar_clave(corta_compuesta, "felix") != []
    assert validar_clave(corta_descompuesta, "felix") != []


@pytest.mark.parametrize(
    "clave", ["12345678", "PASSWORD", "Contraseña", "contrasena1", "QwertyUI", "Bienvenido"]
)
def test_las_claves_comunes_se_rechazan_sin_importar_mayusculas_ni_tildes(clave):
    problemas = validar_clave(clave, "felix")
    assert any("comun" in p for p in problemas)


def test_la_lista_rechaza_la_clave_exacta_pero_no_una_que_solo_la_contiene():
    assert validar_clave("mi-password-segura", "felix") == []


def test_se_informan_todos_los_problemas_a_la_vez():
    problemas = validar_clave("qwerty", "qwerty")
    assert len(problemas) == 2


def test_exigir_lanza_un_error_con_la_lista_de_problemas():
    with pytest.raises(ClaveInvalidaError) as informacion:
        exigir_clave_valida("qwerty", "qwerty")
    assert len(informacion.value.problemas) == 2
    assert isinstance(informacion.value, ValueError)


def test_exigir_no_lanza_nada_con_una_clave_buena():
    exigir_clave_valida("Tren-azul-47", "felix")


def test_una_clave_que_no_es_texto_se_rechaza():
    with pytest.raises(TypeError):
        validar_clave(12345678, "felix")


def test_la_lista_de_claves_comunes_esta_bien_formada():
    for clave in CLAVES_COMUNES:
        assert clave == clave.casefold()
        assert clave.isascii()
        assert len(clave) >= CLAVE_MINIMA
