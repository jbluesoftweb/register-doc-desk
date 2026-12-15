from datetime import date, datetime

import pytest

from registerdoc.domain.documento import Documento
from registerdoc.domain.tipo_doc import TipoDoc
from registerdoc.repositories.documento_repositorio import FiltroDocumentos, PaginaDocumentos
from registerdoc.ui.presentacion_documentos import (
    ETIQUETA_TODOS,
    construir_filtro,
    fila_documento,
    normalizar_asunto,
    numero_de_fila,
    parsear_fecha,
    puede_anular_documento,
    puede_avanzar,
    puede_des_anular_documento,
    puede_editar_documento,
    puede_retroceder,
    resumen_pagina,
    tipos_para_editar,
)

TIPOS = {"Oficio": 1, "Informe": 2}


def documento(**cambios):
    datos = {
        "tipo_doc_id": 1,
        "indicativo": "OF-001-2026",
        "fecha_doc": date(2026, 3, 7),
        "asunto": "Solicitud de materiales",
        "folio": "3",
    }
    datos.update(cambios)
    return Documento(**datos)


def pagina(total, numero=1, tamano=20):
    return PaginaDocumentos(documentos=[], total=total, pagina=numero, tamano=tamano)


# --- construir_filtro ---


def test_todos_significa_sin_filtro():
    filtro = construir_filtro("", ETIQUETA_TODOS, ETIQUETA_TODOS, TIPOS)
    assert filtro == FiltroDocumentos()


def test_un_filtro_con_todo_elegido():
    filtro = construir_filtro("  materiales ", "2026", "Informe", TIPOS)
    assert filtro == FiltroDocumentos(anio=2026, tipo_doc_id=2, texto="materiales")


def test_los_controles_vacios_tambien_significan_sin_filtro():
    assert construir_filtro("", "", "", TIPOS) == FiltroDocumentos()


def test_un_anio_que_no_es_numero_se_rechaza():
    with pytest.raises(ValueError):
        construir_filtro("", "abc", ETIQUETA_TODOS, TIPOS)


# --- fila_documento ---


def test_la_fila_muestra_la_fecha_como_dia_mes_anio_y_el_nombre_del_tipo():
    fila = fila_documento(documento(), {1: "Oficio"})
    assert fila == ("07/03/2026", "Oficio", "OF-001-2026", "Solicitud de materiales", "3", "")


def test_un_documento_anulado_muestra_el_estado():
    anulado = documento()
    anulado.anular(1, "Error de digitacion", datetime(2026, 3, 8, 9, 0, 0))
    assert fila_documento(anulado, {1: "Oficio"})[5] == "ANULADO"


def test_un_tipo_que_no_esta_en_el_catalogo_no_rompe_la_fila():
    assert fila_documento(documento(tipo_doc_id=99), {1: "Oficio"})[1] == "(desconocido)"


# --- paginacion ---


@pytest.mark.parametrize(
    ("total", "numero", "esperado"),
    [
        (0, 1, "Sin documentos"),
        (1, 1, "Página 1 de 1 — 1 documento"),
        (45, 2, "Página 2 de 3 — 45 documentos"),
        (20, 1, "Página 1 de 1 — 20 documentos"),
    ],
)
def test_resumen_de_pagina(total, numero, esperado):
    assert resumen_pagina(pagina(total, numero)) == esperado


def test_los_botones_de_pagina_siguen_los_limites():
    primera, media, ultima = pagina(45, 1), pagina(45, 2), pagina(45, 3)
    assert (puede_retroceder(primera), puede_avanzar(primera)) == (False, True)
    assert (puede_retroceder(media), puede_avanzar(media)) == (True, True)
    assert (puede_retroceder(ultima), puede_avanzar(ultima)) == (True, False)
    vacia = pagina(0)
    assert (puede_retroceder(vacia), puede_avanzar(vacia)) == (False, False)


# --- parsear_fecha ---


@pytest.mark.parametrize(
    ("texto", "esperada"),
    [
        ("07/03/2026", date(2026, 3, 7)),
        ("7/3/2026", date(2026, 3, 7)),
        ("  31/12/2025 ", date(2025, 12, 31)),
        ("29/02/2024", date(2024, 2, 29)),
    ],
)
def test_parsear_fecha_acepta_dia_mes_anio(texto, esperada):
    assert parsear_fecha(texto) == esperada


@pytest.mark.parametrize(
    "texto",
    ["2026-03-07", "31/02/2026", "29/02/2025", "07/13/2026", "07/03/26", "ayer", "7-3-2026"],
)
def test_parsear_fecha_rechaza_lo_que_no_es_una_fecha_dia_mes_anio(texto):
    with pytest.raises(ValueError, match="dd/mm/aaaa"):
        parsear_fecha(texto)


@pytest.mark.parametrize("texto", ["", "   "])
def test_parsear_fecha_vacia_dice_que_es_obligatoria(texto):
    with pytest.raises(ValueError, match="obligatoria"):
        parsear_fecha(texto)


# --- normalizar_asunto ---


def test_el_asunto_queda_en_una_sola_linea_sin_espacios_repetidos():
    assert normalizar_asunto("  Solicitud\n  de   materiales\t\nde oficina ") == (
        "Solicitud de materiales de oficina"
    )


def test_un_asunto_vacio_o_de_espacios_queda_vacio():
    assert normalizar_asunto("  \n ") == ""


def test_la_numeracion_sigue_contando_entre_paginas():
    primera = pagina(60, numero=1, tamano=25)
    segunda = pagina(60, numero=2, tamano=25)

    assert numero_de_fila(primera, 0) == 1
    assert numero_de_fila(primera, 24) == 25
    assert numero_de_fila(segunda, 0) == 26
    assert numero_de_fila(segunda, 19) == 45


# --- tipos_para_editar ---


def test_al_editar_se_ofrecen_los_tipos_activos():
    tipos = [TipoDoc("Oficio", id=1), TipoDoc("Informe", id=2)]
    assert tipos_para_editar(tipos, 1) == {"Oficio": 1, "Informe": 2}


def test_al_editar_se_conserva_el_tipo_actual_aunque_este_desactivado():
    tipos = [TipoDoc("Oficio", id=1), TipoDoc("Memorando", activo=False, id=3)]
    assert tipos_para_editar(tipos, 3) == {"Oficio": 1, "Memorando": 3}


def test_al_editar_no_se_ofrecen_otros_tipos_desactivados():
    tipos = [TipoDoc("Oficio", id=1), TipoDoc("Memorando", activo=False, id=3)]
    assert tipos_para_editar(tipos, 1) == {"Oficio": 1}


# --- puede_editar_documento ---


def test_sin_documento_elegido_no_se_puede_editar():
    assert puede_editar_documento(None) is False


def test_un_documento_vigente_se_puede_editar():
    assert puede_editar_documento(documento()) is True


def test_un_documento_anulado_no_se_puede_editar():
    anulado = documento()
    anulado.anular(1, "Error de digitacion", datetime(2026, 3, 8, 10, 0))
    assert puede_editar_documento(anulado) is False


# --- puede_anular_documento / puede_des_anular_documento ---


def _anulado():
    anulado = documento()
    anulado.anular(1, "Error de digitacion", datetime(2026, 3, 8, 10, 0))
    return anulado


def test_sin_documento_elegido_no_se_puede_anular_ni_des_anular():
    assert puede_anular_documento(None) is False
    assert puede_des_anular_documento(None) is False


def test_un_documento_vigente_se_puede_anular_pero_no_des_anular():
    assert puede_anular_documento(documento()) is True
    assert puede_des_anular_documento(documento()) is False


def test_un_documento_anulado_se_puede_des_anular_pero_no_anular():
    assert puede_anular_documento(_anulado()) is False
    assert puede_des_anular_documento(_anulado()) is True
