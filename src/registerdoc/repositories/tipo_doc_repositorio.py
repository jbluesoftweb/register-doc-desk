import sqlite3

from registerdoc.domain.tipo_doc import TipoDoc
from registerdoc.repositories.errores import RegistroDuplicadoError, RegistroNoEncontradoError

INSERTAR = "INSERT INTO tipo_doc (nombre, activo) VALUES (?, ?)"
ACTUALIZAR = "UPDATE tipo_doc SET nombre = ?, activo = ? WHERE id = ?"
SELECCIONAR = "SELECT id, nombre, activo FROM tipo_doc"


def _a_entidad(fila: sqlite3.Row) -> TipoDoc:
    return TipoDoc(nombre=fila["nombre"], activo=bool(fila["activo"]), id=fila["id"])


def _es_duplicado(error: sqlite3.IntegrityError) -> bool:
    return "UNIQUE" in str(error)


class TipoDocRepositorio:
    """Acceso a la tabla tipo_doc. No hace commit: eso lo decide el servicio."""

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self._conexion = conexion

    def crear(self, tipo: TipoDoc) -> TipoDoc:
        try:
            cursor = self._conexion.execute(INSERTAR, (tipo.nombre, int(tipo.activo)))
        except sqlite3.IntegrityError as error:
            if _es_duplicado(error):
                raise RegistroDuplicadoError(f"Ya existe el tipo '{tipo.nombre}'.") from error
            raise
        tipo.id = cursor.lastrowid
        return tipo

    def actualizar(self, tipo: TipoDoc) -> None:
        if tipo.id is None:
            raise ValueError("No se puede actualizar un tipo que aun no fue guardado.")
        try:
            cursor = self._conexion.execute(ACTUALIZAR, (tipo.nombre, int(tipo.activo), tipo.id))
        except sqlite3.IntegrityError as error:
            if _es_duplicado(error):
                raise RegistroDuplicadoError(f"Ya existe el tipo '{tipo.nombre}'.") from error
            raise
        if cursor.rowcount == 0:
            raise RegistroNoEncontradoError(f"No existe el tipo con id {tipo.id}.")

    def obtener_por_id(self, id_tipo: int) -> TipoDoc | None:
        fila = self._conexion.execute(SELECCIONAR + " WHERE id = ?", (id_tipo,)).fetchone()
        return None if fila is None else _a_entidad(fila)

    def listar(self, solo_activos: bool = False) -> list[TipoDoc]:
        consulta = SELECCIONAR
        if solo_activos:
            consulta += " WHERE activo = 1"
        consulta += " ORDER BY nombre COLLATE NOCASE"
        return [_a_entidad(fila) for fila in self._conexion.execute(consulta)]
