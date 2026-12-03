import unicodedata
from dataclasses import dataclass
from datetime import date, datetime

INDICATIVO_MAXIMO = 100
ASUNTO_MAXIMO = 2000
FOLIO_MAXIMO = 100
MOTIVO_MINIMO = 5
MOTIVO_MAXIMO = 500


def normalizar_para_busqueda(texto: str) -> str:
    """Pasa a minusculas y quita tildes, para comparar textos sin que importen los acentos."""
    descompuesto = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in descompuesto if not unicodedata.combining(c))
    return sin_tildes.casefold()


@dataclass
class Documento:
    tipo_doc_id: int
    indicativo: str
    fecha_doc: date
    asunto: str
    folio: str = ""
    anulado: bool = False
    anulado_por: int | None = None
    anulado_en: datetime | None = None
    motivo_anulacion: str | None = None
    creado_por: int | None = None
    creado_en: datetime | None = None
    modificado_por: int | None = None
    modificado_en: datetime | None = None
    id: int | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.tipo_doc_id, int)
            or isinstance(self.tipo_doc_id, bool)
            or self.tipo_doc_id < 1
        ):
            raise ValueError("El tipo de documento es obligatorio")

        self.indicativo = self.indicativo.strip()
        if self.indicativo == "":
            raise ValueError("El indicativo es obligatorio")
        if len(self.indicativo) > INDICATIVO_MAXIMO:
            raise ValueError(f"El indicativo no puede superar {INDICATIVO_MAXIMO} caracteres")

        if not isinstance(self.fecha_doc, date) or isinstance(self.fecha_doc, datetime):
            raise TypeError("La fecha del documento debe ser una fecha completa (date)")

        self.asunto = self.asunto.strip()
        if self.asunto == "":
            raise ValueError("El asunto es obligatorio")
        if len(self.asunto) > ASUNTO_MAXIMO:
            raise ValueError(f"El asunto no puede superar {ASUNTO_MAXIMO} caracteres")

        self.folio = self.folio.strip()
        if len(self.folio) > FOLIO_MAXIMO:
            raise ValueError(f"El folio no puede superar {FOLIO_MAXIMO} caracteres")

        datos_anulacion = (self.anulado_por, self.anulado_en, self.motivo_anulacion)
        if self.anulado and any(dato is None for dato in datos_anulacion):
            raise ValueError("Un documento anulado debe tener usuario, fecha y motivo")
        if not self.anulado and any(dato is not None for dato in datos_anulacion):
            raise ValueError("Un documento no anulado no puede tener datos de anulacion")

    @property
    def asunto_busqueda(self) -> str:
        """Asunto en minusculas y sin tildes, para buscar sin que importen los acentos."""
        return normalizar_para_busqueda(self.asunto)

    def validar_fecha_no_futura(self, hoy: date) -> None:
        if self.fecha_doc > hoy:
            raise ValueError("La fecha del documento no puede ser posterior a hoy")

    def anular(self, usuario_id: int, motivo: str, ahora: datetime) -> None:
        if self.anulado:
            raise ValueError("El documento ya esta anulado")
        motivo = motivo.strip()
        if not MOTIVO_MINIMO <= len(motivo) <= MOTIVO_MAXIMO:
            raise ValueError(
                f"El motivo debe tener entre {MOTIVO_MINIMO} y {MOTIVO_MAXIMO} caracteres"
            )
        self.anulado = True
        self.anulado_por = usuario_id
        self.anulado_en = ahora
        self.motivo_anulacion = motivo
        self.modificado_por = usuario_id
        self.modificado_en = ahora

    def des_anular(self, usuario_id: int, ahora: datetime) -> None:
        if not self.anulado:
            raise ValueError("El documento no esta anulado")
        self.anulado = False
        self.anulado_por = None
        self.anulado_en = None
        self.motivo_anulacion = None
        self.modificado_por = usuario_id
        self.modificado_en = ahora
