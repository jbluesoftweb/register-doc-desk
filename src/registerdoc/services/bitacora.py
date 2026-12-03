import sqlite3

from registerdoc.domain.permisos import Permiso
from registerdoc.repositories.bitacora_repositorio import BitacoraRepositorio, PaginaEventos
from registerdoc.repositories.documento_repositorio import TAMANO_PAGINA_POR_DEFECTO
from registerdoc.services.autenticacion import SesionUsuario
from registerdoc.services.autorizacion import Autorizador


class ServicioBitacora:
    """Consulta de la bitacora de accesos (solo ADMIN y SISTEMAS).

    Es solo de lectura: los eventos los registran los servicios de autenticacion y de
    usuarios, y la base de datos impide modificarlos o eliminarlos.
    """

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self._autorizador = Autorizador(conexion)
        self._bitacora = BitacoraRepositorio(conexion)

    def consultar(
        self,
        sesion: SesionUsuario,
        pagina: int = 1,
        tamano: int = TAMANO_PAGINA_POR_DEFECTO,
    ) -> PaginaEventos:
        """Devuelve una pagina de eventos, del mas reciente al mas antiguo."""
        self._autorizador.exigir(sesion, Permiso.BITACORA_CONSULTAR)
        return self._bitacora.listar(pagina, tamano)
