import math
import sqlite3
from collections.abc import Collection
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
ULTIMO_EVENTO = """
SELECT id, usuario_id, username_intentado, evento, fecha_hora
FROM bitacora_acceso
WHERE username_intentado = ?"""
ULTIMOS_FALLIDOS = """
SELECT fecha_hora FROM bitacora_acceso
WHERE username_intentado = ? AND evento = ? AND (? IS NULL OR id > ?)
ORDER BY id DESC
LIMIT ?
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

    def ultimos_fallidos(
        self, username: str, cantidad: int, despues_del_evento: int | None = None
    ) -> list[datetime]:
        """Horas de los ultimos LOGIN_FALLIDO de un usuario, del mas reciente al mas antiguo.

        Con `despues_del_evento` (un id de la bitacora), solo los registrados despues de ese
        evento. Se ordena por id y no por hora: el id siempre refleja el orden real.
        """
        normalizado = username.strip().lower()
        filas = self._conexion.execute(
            ULTIMOS_FALLIDOS,
            (
                normalizado,
                TipoEvento.LOGIN_FALLIDO.value,
                despues_del_evento,
                despues_del_evento,
                cantidad,
            ),
        )
        return [datetime.fromisoformat(fila["fecha_hora"]) for fila in filas]

    def ultimo_evento(self, username: str, tipos: Collection[TipoEvento]) -> EventoAcceso | None:
        """Evento mas reciente de un usuario entre los `tipos` dados, o None si no hay."""
        if len(tipos) == 0:
            return None
        normalizado = username.strip().lower()
        marcadores = ", ".join("?" for _ in tipos)
        consulta = ULTIMO_EVENTO + f" AND evento IN ({marcadores}) ORDER BY id DESC LIMIT 1"
        parametros = (normalizado, *(tipo.value for tipo in tipos))
        fila = self._conexion.execute(consulta, parametros).fetchone()
        return None if fila is None else _a_entidad(fila)
