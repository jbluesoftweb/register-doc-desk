from datetime import date, datetime

import pytest

from registerdoc.domain.documento import Documento
from registerdoc.domain.tipo_doc import TipoDoc
from registerdoc.repositories.documento_repositorio import FiltroDocumentos, PaginaDocumentos
from registerdoc.services.documentos import DetalleDocumento
from registerdoc.ui.presentacion_documentos import (
    ETIQUETA_TODOS,
    TIPO_DESCONOCIDO,
    USUARIO_DESCONOCIDO,
    construir_filtro,
    fila_documento,
    formatear_fecha,
    formatear_fecha_hora,
    lineas_detalle,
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


# --- formatear_fecha / formatear_fecha_hora ---


def test_formatear_fecha_usa_dia_mes_anio_con_ceros():
    assert formatear_fecha(date(2026, 3, 7)) == "07/03/2026"


def test_formatear_fecha_hora_usa_24_horas_y_no_muestra_segundos():
    assert formatear_fecha_hora(datetime(2026, 3, 7, 9, 5, 59)) == "07/03/2026 09:05"
    assert formatear_fecha_hora(datetime(2026, 12, 31, 23, 0)) == "31/12/2026 23:00"


def test_formatear_fecha_es_el_inverso_de_parsear_fecha():
    assert parsear_fecha(formatear_fecha(date(2024, 2, 29))) == date(2024, 2, 29)


# --- lineas_detalle ---

REGISTRADO_EN = datetime(2026, 3, 7, 9, 5, 30)
MODIFICADO_EN = datetime(2026, 3, 8, 14, 30)
ANULADO_EN = datetime(2026, 3, 9, 16, 45)


def detalle(doc=None, **nombres):
    if doc is None:
        doc = documento(creado_por=1, creado_en=REGISTRADO_EN)
    datos = {
        "tipo_nombre": "Oficio",
        "registrado_por": "Ana Perez",
        "modificado_por": None,
        "anulado_por": None,
    }
    datos.update(nombres)
    return DetalleDocumento(documento=doc, **datos)


def detalle_anulado(**nombres):
    doc = documento(creado_por=1, creado_en=REGISTRADO_EN)
    doc.anular(2, "Emitido por error", ANULADO_EN)
    nombres.setdefault("modificado_por", "Carla Diaz")
    nombres.setdefault("anulado_por", "Carla Diaz")
    return detalle(doc, **nombres)


def test_detalle_de_un_documento_vigente_nunca_modificado():
    assert lineas_detalle(detalle()) == [
        ("Tipo", "Oficio"),
        ("Indicativo", "OF-001-2026"),
        ("Fecha del documento", "07/03/2026"),
        ("Asunto", "Solicitud de materiales"),
        ("Folio", "3"),
        ("Estado", "Vigente"),
        ("Registrado por", "Ana Perez — 07/03/2026 09:05"),
    ]


def test_detalle_de_un_documento_modificado_muestra_la_ultima_modificacion():
    doc = documento(
        creado_por=1, creado_en=REGISTRADO_EN, modificado_por=2, modificado_en=MODIFICADO_EN
    )
    lineas = dict(lineas_detalle(detalle(doc, modificado_por="Beto Rios")))
    assert lineas["Última modificación"] == "Beto Rios — 08/03/2026 14:30"
    assert lineas["Estado"] == "Vigente"
    assert "Anulado por" not in lineas


def test_detalle_de_un_documento_anulado_muestra_los_datos_de_anulacion():
    lineas = dict(lineas_detalle(detalle_anulado()))
    assert lineas["Estado"] == "ANULADO"
    assert lineas["Anulado por"] == "Carla Diaz"
    assert lineas["Fecha de anulación"] == "09/03/2026 16:45"
    assert lineas["Motivo"] == "Emitido por error"
    # Anular tambien cuenta como modificacion.
    assert lineas["Última modificación"] == "Carla Diaz — 09/03/2026 16:45"


def test_el_orden_de_las_etiquetas_es_el_pedido():
    etiquetas = [etiqueta for etiqueta, _ in lineas_detalle(detalle_anulado())]
    assert etiquetas == [
        "Tipo",
        "Indicativo",
        "Fecha del documento",
        "Asunto",
        "Folio",
        "Estado",
        "Registrado por",
        "Última modificación",
        "Anulado por",
        "Fecha de anulación",
        "Motivo",
    ]


def test_un_folio_vacio_se_muestra_como_raya():
    doc = documento(folio="", creado_por=1, creado_en=REGISTRADO_EN)
    assert dict(lineas_detalle(detalle(doc)))["Folio"] == "—"


def test_los_nombres_que_no_se_encontraron_se_muestran_como_desconocidos():
    lineas = dict(
        lineas_detalle(
            detalle_anulado(
                tipo_nombre=None, registrado_por=None, modificado_por=None, anulado_por=None
            )
        )
    )
    assert lineas["Tipo"] == TIPO_DESCONOCIDO
    assert lineas["Registrado por"] == f"{USUARIO_DESCONOCIDO} — 07/03/2026 09:05"
    assert lineas["Última modificación"] == f"{USUARIO_DESCONOCIDO} — 09/03/2026 16:45"
    assert lineas["Anulado por"] == USUARIO_DESCONOCIDO


def test_usuario_desconocido_es_el_texto_acordado():
    assert USUARIO_DESCONOCIDO == "(usuario desconocido)"


def test_sin_fecha_de_registro_se_muestra_solo_el_nombre():
    # No pasa con datos guardados (el repositorio exige creado_en), pero no debe romper.
    doc = documento()
    assert dict(lineas_detalle(detalle(doc)))["Registrado por"] == "Ana Perez"
