import unicodedata

import pytest

from registerdoc.security.hashing import (
    PARAMETROS_ACTUALES,
    ClaveHasheada,
    ParametrosScrypt,
    hashear_clave,
    necesita_nuevo_hash,
    verificar_clave,
)

RAPIDOS = ParametrosScrypt(n_exp=4, r=1, p=1)  # solo para pruebas: calcula en milisegundos


def test_los_parametros_actuales_son_los_acordados():
    assert PARAMETROS_ACTUALES == ParametrosScrypt(n_exp=17, r=8, p=1)


def test_el_hash_tiene_formato_con_parametros_y_la_sal_va_aparte():
    resultado = hashear_clave("Clave-segura-1", RAPIDOS)
    partes = resultado.password_hash.split("$")
    assert partes[:4] == ["scrypt", "4", "1", "1"]
    assert len(bytes.fromhex(partes[4])) == 32
    assert len(bytes.fromhex(resultado.password_salt)) == 16


def test_la_clave_correcta_verifica_y_la_incorrecta_no():
    resultado = hashear_clave("Clave-segura-1", RAPIDOS)
    assert verificar_clave("Clave-segura-1", *_par(resultado)) is True
    assert verificar_clave("Clave-segura-2", *_par(resultado)) is False
    assert verificar_clave("clave-segura-1", *_par(resultado)) is False
    assert verificar_clave("", *_par(resultado)) is False


def test_la_misma_clave_da_hashes_y_sales_distintos():
    a = hashear_clave("Clave-segura-1", RAPIDOS)
    b = hashear_clave("Clave-segura-1", RAPIDOS)
    assert a.password_salt != b.password_salt
    assert a.password_hash != b.password_hash


def test_ni_el_hash_ni_la_sal_contienen_la_clave():
    resultado = hashear_clave("Clave-segura-1", RAPIDOS)
    assert "Clave-segura-1" not in resultado.password_hash
    assert "Clave-segura-1" not in resultado.password_salt


def test_el_repr_oculta_el_hash_y_la_sal():
    resultado = hashear_clave("Clave-segura-1", RAPIDOS)
    texto = repr(resultado)
    assert resultado.password_hash not in texto
    assert resultado.password_salt not in texto


def test_verifica_con_los_parametros_guardados_en_el_hash_no_con_los_actuales():
    antiguo = hashear_clave("Clave-segura-1", RAPIDOS)
    assert verificar_clave("Clave-segura-1", *_par(antiguo)) is True


def test_letras_compuestas_y_descompuestas_son_la_misma_clave():
    compuesta = unicodedata.normalize("NFC", "contraseña-segura")
    descompuesta = unicodedata.normalize("NFD", "contraseña-segura")
    assert compuesta != descompuesta  # son textos distintos para Python...
    resultado = hashear_clave(compuesta, RAPIDOS)
    assert verificar_clave(descompuesta, *_par(resultado)) is True  # ...pero la misma clave


@pytest.mark.parametrize(
    "hash_danado",
    [
        "",
        "texto-cualquiera",
        "bcrypt$4$1$1$" + "ab" * 32,
        "scrypt$x$1$1$" + "ab" * 32,
        "scrypt$4$1$1$zz",
        "scrypt$4$1$1$" + "ab" * 31,
        "scrypt$4$1$1",
        "scrypt$4$1$1$" + "ab" * 32 + "$extra",
        "scrypt$1$1$1$" + "ab" * 32,
        "scrypt$40$8$1$" + "ab" * 32,
        "scrypt$4$999$1$" + "ab" * 32,
        "scrypt$4$1$999$" + "ab" * 32,
    ],
)
def test_un_hash_danado_o_peligroso_da_false_sin_calcular(hash_danado):
    sal = "00" * 16
    assert verificar_clave("Clave-segura-1", hash_danado, sal) is False


def test_una_sal_danada_o_vacia_da_false():
    resultado = hashear_clave("Clave-segura-1", RAPIDOS)
    assert verificar_clave("Clave-segura-1", resultado.password_hash, "no-es-hex") is False
    assert verificar_clave("Clave-segura-1", resultado.password_hash, "") is False


def test_un_hash_alterado_en_un_caracter_no_verifica():
    resultado = hashear_clave("Clave-segura-1", RAPIDOS)
    original = resultado.password_hash
    ultimo = "0" if original[-1] != "0" else "1"
    assert (
        verificar_clave("Clave-segura-1", original[:-1] + ultimo, resultado.password_salt) is False
    )


def test_una_clave_que_no_es_texto_se_rechaza():
    with pytest.raises(TypeError):
        hashear_clave(12345678, RAPIDOS)
    resultado = hashear_clave("Clave-segura-1", RAPIDOS)
    assert verificar_clave(None, *_par(resultado)) is False


def test_necesita_nuevo_hash_si_es_mas_debil_o_ilegible():
    debil = hashear_clave("Clave-segura-1", RAPIDOS)
    assert necesita_nuevo_hash(debil.password_hash) is True
    assert necesita_nuevo_hash(debil.password_hash, RAPIDOS) is False
    assert necesita_nuevo_hash("basura") is True


def test_con_los_parametros_reales_se_crea_y_verifica():
    resultado = hashear_clave("Clave-segura-1")
    assert resultado.password_hash.startswith("scrypt$17$8$1$")
    assert verificar_clave("Clave-segura-1", *_par(resultado)) is True
    assert necesita_nuevo_hash(resultado.password_hash) is False


def test_clave_hasheada_es_inmutable():
    resultado = ClaveHasheada(password_hash="a", password_salt="b")
    with pytest.raises(AttributeError):
        resultado.password_hash = "otro"


def _par(resultado):
    return resultado.password_hash, resultado.password_salt
