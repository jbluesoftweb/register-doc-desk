import math
import sqlite3
from dataclasses import dataclass
from datetime import datetime

from registerdoc.domain.evento_acceso import EventoAcceso, TipoEvento
from registerdoc.repositories.documento_repositorio import (
    TAMANO_PAGINA_MAXIMO,
    TAMANO_PAGINA_POR_DEFECTO,
)

INSERTAR = """
INSERT INTO bitacora_acceso (usuario_id, username_intentado, evento, fecha_hora)
VALUES (?, ?, ?, ?)
"""
SELECCIONAR = """
SELECT id, usuario_id, username_intentado, evento, fecha_hora
FROM bitacora_acceso
ORDER BY fecha_hora DESC, id DESC
LIMIT ? OFFSET ?
"""
CONTAR = "SELECT COUNT(*) FROM bitacora_acceso"
CONTAR_FALLIDOS_DESDE = """
SELECT COUNT(*) FROM bitacora_acceso
WHERE username_intentado = ? AND evento = ? AND fecha_hora >= ?
"""


@dataclass(frozen=True)
class PaginaEventos:
    eventos: list[EventoAcceso]
    total: int
    pagina: int
    tamano: int

    @property
    def total_paginas(self) -> int:
        return max(1, math.ceil(self.total / self.tamano))


def _momento_a_texto(valor: datetime) -> str:
    # Ancho fijo (siempre con microsegundos): el texto se ordena y se compara como el tiempo.
    return valor.isoformat(timespec="microseconds")


def _a_entidad(fila: sqlite3.Row) -> EventoAcceso:
    return EventoAcceso(
        evento=TipoEvento(fila["evento"]),
        username_intentado=fila["username_intentado"],
        fecha_hora=datetime.fromisoformat(fila["fecha_hora"]),
        usuario_id=fila["usuario_id"],
        id=fila["id"],
    )


class BitacoraRepositorio:
    """Acceso a la tabla bitacora_acceso. No hace commit: eso lo decide el servicio.

    Solo agrega y consulta: la base impide modificar o eliminar renglones.
    """

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self._conexion = conexion

    def registrar(self, evento: EventoAcceso) -> EventoAcceso:
        cursor = self._conexion.execute(
            INSERTAR,
            (
                evento.usuario_id,
                evento.username_intentado,
                evento.evento.value,
                _momento_a_texto(evento.fecha_hora),
            ),
        )
        evento.id = cursor.lastrowid
        return evento

    def listar(self, pagina: int = 1, tamano: int = TAMANO_PAGINA_POR_DEFECTO) -> PaginaEventos:
        """Devuelve una pagina de eventos, del mas reciente al mas antiguo."""
        if pagina < 1:
            raise ValueError("La pagina debe ser 1 o mayor.")
        if not 1 <= tamano <= TAMANO_PAGINA_MAXIMO:
            raise ValueError(f"El tamano de pagina debe estar entre 1 y {TAMANO_PAGINA_MAXIMO}.")
        filas = self._conexion.execute(SELECCIONAR, (tamano, (pagina - 1) * tamano)).fetchall()
        return PaginaEventos(
            eventos=[_a_entidad(fila) for fila in filas],
            total=self.contar(),
            pagina=pagina,
            tamano=tamano,
        )

    def contar(self) -> int:
        return self._conexion.execute(CONTAR).fetchone()[0]

    def contar_fallidos_desde(self, username: str, desde: datetime) -> int:
        """Cuenta los LOGIN_FALLIDO de un usuario desde un momento dado (incluido)."""
        normalizado = username.strip().lower()
        return self._conexion.execute(
            CONTAR_FALLIDOS_DESDE,
            (normalizado, TipoEvento.LOGIN_FALLIDO.value, _momento_a_texto(desde)),
        ).fetchone()[0]
