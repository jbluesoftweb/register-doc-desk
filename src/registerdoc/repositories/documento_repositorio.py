import math
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from registerdoc.domain.documento import Documento, normalizar_para_busqueda
from registerdoc.repositories.errores import RegistroNoEncontradoError

TAMANO_PAGINA_POR_DEFECTO = 20
TAMANO_PAGINA_MAXIMO = 100
BUSQUEDA_MAXIMA = 200

INSERTAR = """
INSERT INTO registro_doc (tipo_doc_id, indicativo, fecha_doc, asunto, asunto_busqueda,
                          folio, anulado, anulado_por, anulado_en, motivo_anulacion,
                          creado_por, creado_en, modificado_por, modificado_en)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""
ACTUALIZAR_DATOS = """
UPDATE registro_doc
SET tipo_doc_id = ?, indicativo = ?, fecha_doc = ?, asunto = ?, asunto_busqueda = ?,
    folio = ?, modificado_por = ?, modificado_en = ?
WHERE id = ?
"""
ACTUALIZAR_ANULACION = """
UPDATE registro_doc
SET anulado = ?, anulado_por = ?, anulado_en = ?, motivo_anulacion = ?,
    modificado_por = ?, modificado_en = ?
WHERE id = ?
"""
SELECCIONAR = """
SELECT id, tipo_doc_id, indicativo, fecha_doc, asunto, folio, anulado, anulado_por,
       anulado_en, motivo_anulacion, creado_por, creado_en, modificado_por, modificado_en
FROM registro_doc
"""
ORDEN = " ORDER BY fecha_doc DESC, id DESC"
CONTAR = "SELECT COUNT(*) FROM registro_doc"


ANIOS = "SELECT DISTINCT anio FROM registro_doc ORDER BY anio DESC"
RESUMIR = """
SELECT COUNT(*), COALESCE(SUM(anio = ?), 0), COALESCE(SUM(anulado), 0)
FROM registro_doc
"""


@dataclass(frozen=True)
class FiltroDocumentos:
    """Criterios de busqueda. Un criterio vacio (None o "") no filtra."""

    anio: int | None = None
    tipo_doc_id: int | None = None
    texto: str = ""


@dataclass(frozen=True)
class PaginaDocumentos:
    documentos: list[Documento]
    total: int
    pagina: int
    tamano: int

    @property
    def total_paginas(self) -> int:
        return max(1, math.ceil(self.total / self.tamano))


@dataclass(frozen=True)
class ResumenDocumentos:
    """Los contadores de la pantalla de inicio. Los anulados cuentan en el total."""

    total: int
    del_anio: int
    anulados: int
    anio: int


def _fecha_a_texto(valor: date) -> str:
    return valor.isoformat()


def _momento_a_texto(valor: datetime | None) -> str | None:
    return None if valor is None else valor.isoformat()


def _texto_a_momento(valor: str | None) -> datetime | None:
    return None if valor is None else datetime.fromisoformat(valor)


def _a_entidad(fila: sqlite3.Row) -> Documento:
    return Documento(
        tipo_doc_id=fila["tipo_doc_id"],
        indicativo=fila["indicativo"],
        fecha_doc=date.fromisoformat(fila["fecha_doc"]),
        asunto=fila["asunto"],
        folio=fila["folio"],
        anulado=bool(fila["anulado"]),
        anulado_por=fila["anulado_por"],
        anulado_en=_texto_a_momento(fila["anulado_en"]),
        motivo_anulacion=fila["motivo_anulacion"],
        creado_por=fila["creado_por"],
        creado_en=_texto_a_momento(fila["creado_en"]),
        modificado_por=fila["modificado_por"],
        modificado_en=_texto_a_momento(fila["modificado_en"]),
        id=fila["id"],
    )


def _escapar_like(palabra: str) -> str:
    """Hace que % y _ se busquen como caracteres normales y no como comodines."""
    return palabra.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _construir_where(filtro: FiltroDocumentos) -> tuple[str, list[object]]:
    condiciones: list[str] = []
    parametros: list[object] = []
    if filtro.anio is not None:
        condiciones.append("anio = ?")
        parametros.append(filtro.anio)
    if filtro.tipo_doc_id is not None:
        condiciones.append("tipo_doc_id = ?")
        parametros.append(filtro.tipo_doc_id)
    if len(filtro.texto) > BUSQUEDA_MAXIMA:
        raise ValueError(f"La busqueda no puede superar {BUSQUEDA_MAXIMA} caracteres.")
    for palabra in normalizar_para_busqueda(filtro.texto).split():
        condiciones.append("asunto_busqueda LIKE ? ESCAPE '\\'")
        parametros.append(f"%{_escapar_like(palabra)}%")
    if not condiciones:
        return "", parametros
    return " WHERE " + " AND ".join(condiciones), parametros


class DocumentoRepositorio:
    """Acceso a la tabla registro_doc. No hace commit: eso lo decide el servicio.

    No existe un metodo para eliminar: los documentos solo se anulan.
    """

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self._conexion = conexion

    def crear(self, documento: Documento) -> Documento:
        if documento.creado_por is None or documento.creado_en is None:
            raise ValueError("El documento debe indicar quien lo creo y cuando.")
        cursor = self._conexion.execute(
            INSERTAR,
            (
                documento.tipo_doc_id,
                documento.indicativo,
                _fecha_a_texto(documento.fecha_doc),
                documento.asunto,
                documento.asunto_busqueda,
                documento.folio,
                int(documento.anulado),
                documento.anulado_por,
                _momento_a_texto(documento.anulado_en),
                documento.motivo_anulacion,
                documento.creado_por,
                _momento_a_texto(documento.creado_en),
                documento.modificado_por,
                _momento_a_texto(documento.modificado_en),
            ),
        )
        documento.id = cursor.lastrowid
        return documento

    def actualizar_datos(self, documento: Documento) -> None:
        """Guarda los campos editables. No toca la anulacion ni quien lo creo."""
        id_documento = self._exigir_id(documento)
        cursor = self._conexion.execute(
            ACTUALIZAR_DATOS,
            (
                documento.tipo_doc_id,
                documento.indicativo,
                _fecha_a_texto(documento.fecha_doc),
                documento.asunto,
                documento.asunto_busqueda,
                documento.folio,
                documento.modificado_por,
                _momento_a_texto(documento.modificado_en),
                id_documento,
            ),
        )
        self._exigir_fila_afectada(cursor, id_documento)

    def actualizar_anulacion(self, documento: Documento) -> None:
        """Guarda solo el estado de anulacion (anular o des-anular) y quien lo modifico."""
        id_documento = self._exigir_id(documento)
        cursor = self._conexion.execute(
            ACTUALIZAR_ANULACION,
            (
                int(documento.anulado),
                documento.anulado_por,
                _momento_a_texto(documento.anulado_en),
                documento.motivo_anulacion,
                documento.modificado_por,
                _momento_a_texto(documento.modificado_en),
                id_documento,
            ),
        )
        self._exigir_fila_afectada(cursor, id_documento)

    def obtener_por_id(self, id_documento: int) -> Documento | None:
        fila = self._conexion.execute(SELECCIONAR + " WHERE id = ?", (id_documento,)).fetchone()
        return None if fila is None else _a_entidad(fila)

    def contar(self, filtro: FiltroDocumentos | None = None) -> int:
        where, parametros = _construir_where(filtro or FiltroDocumentos())
        consulta = CONTAR + where
        return self._conexion.execute(consulta, parametros).fetchone()[0]

    def anios(self) -> list[int]:
        """Los anios con documentos (por su fecha), del mas reciente al mas antiguo."""
        return [fila[0] for fila in self._conexion.execute(ANIOS)]

    def resumir(self, anio: int) -> ResumenDocumentos:
        """Cuenta los documentos: en total, los de la fecha del `anio` indicado y los anulados."""
        total, del_anio, anulados = self._conexion.execute(RESUMIR, (anio,)).fetchone()
        return ResumenDocumentos(total=total, del_anio=del_anio, anulados=anulados, anio=anio)

    def buscar(
        self,
        filtro: FiltroDocumentos | None = None,
        pagina: int = 1,
        tamano: int = TAMANO_PAGINA_POR_DEFECTO,
    ) -> PaginaDocumentos:
        """Devuelve una pagina, de la fecha mas reciente a la mas antigua.

        Si `pagina` supera el total de paginas, la lista de documentos viene vacia.
        """
        if pagina < 1:
            raise ValueError("La pagina debe ser 1 o mayor.")
        if not 1 <= tamano <= TAMANO_PAGINA_MAXIMO:
            raise ValueError(f"El tamano de pagina debe estar entre 1 y {TAMANO_PAGINA_MAXIMO}.")
        filtro = filtro or FiltroDocumentos()
        where, parametros = _construir_where(filtro)
        total = self.contar(filtro)
        filas = self._conexion.execute(
            SELECCIONAR + where + ORDEN + " LIMIT ? OFFSET ?",
            [*parametros, tamano, (pagina - 1) * tamano],
        ).fetchall()
        return PaginaDocumentos(
            documentos=[_a_entidad(fila) for fila in filas],
            total=total,
            pagina=pagina,
            tamano=tamano,
        )

    @staticmethod
    def _exigir_id(documento: Documento) -> int:
        if documento.id is None:
            raise ValueError("No se puede actualizar un documento que aun no fue guardado.")
        return documento.id

    @staticmethod
    def _exigir_fila_afectada(cursor: sqlite3.Cursor, id_documento: int) -> None:
        if cursor.rowcount == 0:
            raise RegistroNoEncontradoError(f"No existe el documento con id {id_documento}.")
