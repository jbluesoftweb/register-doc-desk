from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from registerdoc.domain.documento import (
    ASUNTO_MAXIMO,
    FOLIO_MAXIMO,
    INDICATIVO_MAXIMO,
    MOTIVO_MAXIMO,
    MOTIVO_MINIMO,
    Documento,
)

AHORA = datetime(2026, 11, 30, 10, 0, 0)


def crear(**cambios):
    datos = {
        "tipo_doc_id": 1,
        "indicativo": "OFICIO N 001-2026",
        "fecha_doc": date(2026, 11, 1),
        "asunto": "Solicitud de materiales",
    }
    datos.update(cambios)
    return Documento(**datos)


def test_valores_por_defecto():
    doc = crear()
    assert doc.folio == ""
    assert doc.anulado is False
    assert doc.anulado_por is None
    assert doc.anulado_en is None
    assert doc.motivo_anulacion is None
    assert doc.id is None


def test_los_textos_se_limpian_de_espacios():
    doc = crear(indicativo="  OF-1  ", asunto="  Hola  ", folio="  12  ")
    assert (doc.indicativo, doc.asunto, doc.folio) == ("OF-1", "Hola", "12")


@pytest.mark.parametrize("tipo", [0, -1, None, "1", True])
def test_tipo_doc_invalido_falla(tipo):
    with pytest.raises(ValueError):
        crear(tipo_doc_id=tipo)


@pytest.mark.parametrize("campo", ["indicativo", "asunto"])
@pytest.mark.parametrize("valor", ["", "   "])
def test_campos_obligatorios_vacios_fallan(campo, valor):
    with pytest.raises(ValueError):
        crear(**{campo: valor})


@pytest.mark.parametrize(
    ("campo", "maximo"),
    [("indicativo", INDICATIVO_MAXIMO), ("asunto", ASUNTO_MAXIMO), ("folio", FOLIO_MAXIMO)],
)
def test_limite_de_longitud(campo, maximo):
    assert getattr(crear(**{campo: "x" * maximo}), campo) == "x" * maximo
    with pytest.raises(ValueError):
        crear(**{campo: "x" * (maximo + 1)})


@pytest.mark.parametrize("fecha", ["2026-11-01", None, datetime(2026, 11, 1, 8, 0)])
def test_la_fecha_debe_ser_una_fecha_completa(fecha):
    with pytest.raises(TypeError):
        crear(fecha_doc=fecha)


def test_fecha_no_futura():
    hoy = date(2026, 11, 30)
    crear(fecha_doc=hoy).validar_fecha_no_futura(hoy)
    crear(fecha_doc=hoy - timedelta(days=1)).validar_fecha_no_futura(hoy)
    with pytest.raises(ValueError):
        crear(fecha_doc=hoy + timedelta(days=1)).validar_fecha_no_futura(hoy)


def test_asunto_busqueda_ignora_tildes_y_mayusculas():
    # \u00e9 = e con tilde, \u00f1 = enie
    doc = crear(asunto="Informe de M\u00c9ndez sobre Pe\u00f1a")
    assert doc.asunto_busqueda == "informe de mendez sobre pena"


def test_anular_registra_la_auditoria():
    doc = crear()
    doc.anular(usuario_id=7, motivo="  Error de digitacion  ", ahora=AHORA)
    assert doc.anulado is True
    assert doc.anulado_por == 7
    assert doc.anulado_en == AHORA
    assert doc.motivo_anulacion == "Error de digitacion"
    assert doc.modificado_por == 7
    assert doc.modificado_en == AHORA


def test_anular_dos_veces_falla():
    doc = crear()
    doc.anular(7, "Error de digitacion", AHORA)
    with pytest.raises(ValueError):
        doc.anular(8, "Otro motivo valido", AHORA)
    assert doc.anulado_por == 7


@pytest.mark.parametrize(
    "motivo", ["", "    ", "x" * (MOTIVO_MINIMO - 1), "x" * (MOTIVO_MAXIMO + 1)]
)
def test_motivo_invalido_no_anula(motivo):
    doc = crear()
    with pytest.raises(ValueError):
        doc.anular(7, motivo, AHORA)
    assert doc.anulado is False
    assert doc.anulado_por is None
    assert doc.motivo_anulacion is None


def test_des_anular_limpia_los_datos_y_registra_quien_lo_hizo():
    doc = crear()
    doc.anular(7, "Error de digitacion", AHORA)
    despues = AHORA + timedelta(hours=1)
    doc.des_anular(usuario_id=9, ahora=despues)
    assert doc.anulado is False
    assert doc.anulado_por is None
    assert doc.anulado_en is None
    assert doc.motivo_anulacion is None
    assert doc.modificado_por == 9
    assert doc.modificado_en == despues


def test_des_anular_un_documento_no_anulado_falla():
    with pytest.raises(ValueError):
        crear().des_anular(9, AHORA)


def test_estado_de_anulacion_incoherente_falla():
    with pytest.raises(ValueError):
        crear(anulado=True)
    with pytest.raises(ValueError):
        crear(motivo_anulacion="Sin anular")


def test_un_documento_anulado_completo_se_puede_reconstruir():
    doc = crear(anulado=True, anulado_por=7, anulado_en=AHORA, motivo_anulacion="Duplicado")
    assert doc.anulado is True


def test_replace_vuelve_a_validar_al_editar():
    doc = crear(id=5)
    editado = replace(doc, asunto="  Nuevo asunto  ")
    assert editado.asunto == "Nuevo asunto"
    assert editado.id == 5
    with pytest.raises(ValueError):
        replace(doc, asunto="")
