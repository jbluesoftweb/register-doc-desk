"""Textos y reglas de presentacion de la lista de documentos, sin Tkinter (asi se prueban)."""

from collections.abc import Mapping, Sequence
from datetime import date, datetime

from registerdoc.domain.documento import Documento
from registerdoc.domain.tipo_doc import TipoDoc
from registerdoc.repositories.documento_repositorio import FiltroDocumentos, PaginaDocumentos

ETIQUETA_TODOS = "Todos"
TEXTO_ANULADO = "ANULADO"
TIPO_DESCONOCIDO = "(desconocido)"


def construir_filtro(
    texto: str, anio: str, tipo: str, ids_por_tipo: Mapping[str, int]
) -> FiltroDocumentos:
    """Convierte lo elegido en los controles (todo es texto) en un filtro de busqueda."""
    anio_elegido = None if anio in ("", ETIQUETA_TODOS) else int(anio)
    tipo_elegido = None if tipo in ("", ETIQUETA_TODOS) else ids_por_tipo[tipo]
    return FiltroDocumentos(anio=anio_elegido, tipo_doc_id=tipo_elegido, texto=texto.strip())


def fila_documento(
    documento: Documento, nombres_por_tipo: Mapping[int, str]
) -> tuple[str, str, str, str, str, str]:
    """Los textos de una fila de la tabla: fecha, tipo, indicativo, asunto, folio y estado."""
    return (
        documento.fecha_doc.strftime("%d/%m/%Y"),
        nombres_por_tipo.get(documento.tipo_doc_id, TIPO_DESCONOCIDO),
        documento.indicativo,
        documento.asunto,
        documento.folio,
        TEXTO_ANULADO if documento.anulado else "",
    )


def numero_de_fila(pagina: PaginaDocumentos, posicion: int) -> int:
    """Numero que se muestra en la tabla; sigue contando entre paginas (la 2 empieza en 26)."""
    return (pagina.pagina - 1) * pagina.tamano + posicion + 1


def resumen_pagina(pagina: PaginaDocumentos) -> str:
    """Texto bajo la tabla, por ejemplo: 'Pagina 2 de 5 - 87 documentos'."""
    if pagina.total == 0:
        return "Sin documentos"
    unidad = "documento" if pagina.total == 1 else "documentos"
    return f"Página {pagina.pagina} de {pagina.total_paginas} — {pagina.total} {unidad}"


def puede_retroceder(pagina: PaginaDocumentos) -> bool:
    return pagina.pagina > 1


def puede_avanzar(pagina: PaginaDocumentos) -> bool:
    return pagina.pagina < pagina.total_paginas


def parsear_fecha(texto: str) -> date:
    """Lee una fecha escrita como dd/mm/aaaa (por ejemplo 07/03/2026)."""
    texto = texto.strip()
    if texto == "":
        raise ValueError("La fecha es obligatoria.")
    try:
        return datetime.strptime(texto, "%d/%m/%Y").date()
    except ValueError:
        raise ValueError(
            "La fecha debe escribirse como dd/mm/aaaa y existir, por ejemplo 07/03/2026."
        ) from None


def normalizar_asunto(texto: str) -> str:
    """Deja el asunto en una sola linea: los saltos de linea y espacios repetidos pasan a uno."""
    return " ".join(texto.split())


def tipos_para_editar(tipos: Sequence[TipoDoc], tipo_actual_id: int) -> dict[str, int]:
    """Los tipos que se ofrecen al editar un documento, como {nombre: id}.

    Son los activos, mas el tipo que el documento ya tiene aunque se haya desactivado: asi se
    puede seguir editando sin tener que cambiarle el tipo, pero no se puede pasar a uno inactivo.
    """
    return {
        tipo.nombre: tipo.id
        for tipo in tipos
        if tipo.id is not None and (tipo.activo or tipo.id == tipo_actual_id)
    }


def puede_editar_documento(documento: Documento | None) -> bool:
    """El boton Editar solo se activa con un documento elegido que no este anulado."""
    return documento is not None and not documento.anulado


def puede_anular_documento(documento: Documento | None) -> bool:
    """El boton Anular solo se activa con un documento elegido que siga vigente."""
    return documento is not None and not documento.anulado


def puede_des_anular_documento(documento: Documento | None) -> bool:
    """El boton Des-anular solo se activa con un documento elegido que este anulado."""
    return documento is not None and documento.anulado
