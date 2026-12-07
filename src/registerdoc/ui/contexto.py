import sqlite3
from dataclasses import dataclass

from registerdoc.services.autenticacion import ServicioAutenticacion, SesionUsuario
from registerdoc.services.bitacora import ServicioBitacora
from registerdoc.services.configuracion import ServicioConfiguracion
from registerdoc.services.documentos import ServicioDocumentos
from registerdoc.services.errores import SesionInvalidaError
from registerdoc.services.tipos_doc import ServicioTiposDoc
from registerdoc.services.usuarios import ServicioUsuarios


@dataclass
class Contexto:
    """Todo lo que las pantallas necesitan: los servicios y la sesion de quien esta usando.

    Las pantallas reciben este objeto y nunca tocan la base de datos directamente.
    """

    conexion: sqlite3.Connection
    autenticacion: ServicioAutenticacion
    configuracion: ServicioConfiguracion
    documentos: ServicioDocumentos
    tipos_doc: ServicioTiposDoc
    usuarios: ServicioUsuarios
    bitacora: ServicioBitacora
    sesion: SesionUsuario | None = None

    @classmethod
    def crear(cls, conexion: sqlite3.Connection) -> "Contexto":
        return cls(
            conexion=conexion,
            autenticacion=ServicioAutenticacion(conexion),
            configuracion=ServicioConfiguracion(conexion),
            documentos=ServicioDocumentos(conexion),
            tipos_doc=ServicioTiposDoc(conexion),
            usuarios=ServicioUsuarios(conexion),
            bitacora=ServicioBitacora(conexion),
        )

    def exigir_sesion(self) -> SesionUsuario:
        """La sesion actual; si nadie inicio sesion, lanza SesionInvalidaError."""
        if self.sesion is None:
            raise SesionInvalidaError
        return self.sesion

    def terminar_sesion(self, expirada: bool = False) -> None:
        """Registra el cierre de la sesion actual (o su expiracion) y la olvida.

        Sin sesion abierta no hace nada. La sesion se olvida **antes** de registrar el evento:
        si el registro fallara, de todos modos nadie queda con la sesion abierta.
        """
        sesion = self.sesion
        if sesion is None:
            return
        self.sesion = None
        self.autenticacion.cerrar_sesion(sesion, expirada=expirada)
