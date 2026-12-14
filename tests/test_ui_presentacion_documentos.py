from datetime import date, datetime

import pytest

from registerdoc.domain.documento import Documento
from registerdoc.repositories.documento_repositorio import FiltroDocumentos, PaginaDocumentos
from registerdoc.ui.presentacion_documentos import (
    ETIQUETA_TODOS,
    construir_filtro,
    fila_documento,
    puede_avanzar,
    puede_retroceder,
    resumen_pagina,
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
