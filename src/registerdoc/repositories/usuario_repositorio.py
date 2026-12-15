import sqlite3
from collections.abc import Collection

from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.errores import (
    RegistroDuplicadoError,
    RegistroNoEncontradoError,
    es_duplicado,
)

INSERTAR = """
INSERT INTO usuario (username, nombre_completo, password_hash, password_salt,
                     rol_id, activo, debe_cambiar_clave)
VALUES (?, ?, ?, ?, ?, ?, ?)
"""
ACTUALIZAR_PERFIL = "UPDATE usuario SET nombre_completo = ?, rol_id = ?, activo = ? WHERE id = ?"
ACTUALIZAR_CLAVE = """
UPDATE usuario SET password_hash = ?, password_salt = ?, debe_cambiar_clave = ?
WHERE id = ?
"""
SELECCIONAR = """
SELECT id, username, nombre_completo, password_hash, password_salt,
       rol_id, activo, debe_cambiar_clave
FROM usuario
"""


def _a_entidad(fila: sqlite3.Row) -> Usuario:
    return Usuario(
        username=fila["username"],
        nombre_completo=fila["nombre_completo"],
        rol=Rol(fila["rol_id"]),
        password_hash=fila["password_hash"],
        password_salt=fila["password_salt"],
        activo=bool(fila["activo"]),
        debe_cambiar_clave=bool(fila["debe_cambiar_clave"]),
        id=fila["id"],
    )


class UsuarioRepositorio:
    """Acceso a la tabla usuario. No hace commit: eso lo decide el servicio.

    Guarda y lee el hash y la sal, pero nunca los muestra ni los registra en logs.
    El rol se guarda por su valor numerico (Rol.value), que coincide con rol.id.
    """

    def __init__(self, conexion: sqlite3.Connection) -> None:
        self._conexion = conexion

    def crear(self, usuario: Usuario) -> Usuario:
        try:
            cursor = self._conexion.execute(
                INSERTAR,
                (
                    usuario.username,
                    usuario.nombre_completo,
                    usuario.password_hash,
                    usuario.password_salt,
                    usuario.rol.value,
                    int(usuario.activo),
                    int(usuario.debe_cambiar_clave),
                ),
            )
        except sqlite3.IntegrityError as error:
            if es_duplicado(error):
                raise RegistroDuplicadoError(
                    f"Ya existe el usuario '{usuario.username}'."
                ) from error
            raise
        usuario.id = cursor.lastrowid
        return usuario

    def actualizar_perfil(self, usuario: Usuario) -> None:
        """Cambia nombre completo, rol y estado. No toca el usuario ni la clave."""
        if usuario.id is None:
            raise ValueError("No se puede actualizar un usuario que aun no fue guardado.")
        cursor = self._conexion.execute(
            ACTUALIZAR_PERFIL,
            (usuario.nombre_completo, usuario.rol.value, int(usuario.activo), usuario.id),
        )
        if cursor.rowcount == 0:
            raise RegistroNoEncontradoError(f"No existe el usuario con id {usuario.id}.")

    def cambiar_clave(
        self,
        id_usuario: int,
        password_hash: str,
        password_salt: str,
        debe_cambiar_clave: bool,
    ) -> None:
        """Guarda un hash y una sal nuevos. Es el unico metodo que toca la clave."""
        if password_hash == "" or password_salt == "":
            raise ValueError("El hash y la sal de la contrasena son obligatorios.")
        cursor = self._conexion.execute(
            ACTUALIZAR_CLAVE,
            (password_hash, password_salt, int(debe_cambiar_clave), id_usuario),
        )
        if cursor.rowcount == 0:
            raise RegistroNoEncontradoError(f"No existe el usuario con id {id_usuario}.")

    def obtener_por_id(self, id_usuario: int) -> Usuario | None:
        fila = self._conexion.execute(SELECCIONAR + " WHERE id = ?", (id_usuario,)).fetchone()
        return None if fila is None else _a_entidad(fila)

    def obtener_por_username(self, username: str) -> Usuario | None:
        normalizado = username.strip().lower()
        fila = self._conexion.execute(
            SELECCIONAR + " WHERE username = ?", (normalizado,)
        ).fetchone()
        return None if fila is None else _a_entidad(fila)

    def listar(self, roles: Collection[Rol] | None = None) -> list[Usuario]:
        """Lista usuarios por nombre de usuario. Con `roles`, solo los de esos roles."""
        consulta = SELECCIONAR
        parametros: tuple[int, ...] = ()
        if roles is not None:
            if len(roles) == 0:
                return []
            marcadores = ", ".join("?" for _ in roles)
            consulta += f" WHERE rol_id IN ({marcadores})"
            parametros = tuple(rol.value for rol in roles)
        consulta += " ORDER BY username"
        return [_a_entidad(fila) for fila in self._conexion.execute(consulta, parametros)]

    def nombres_por_ids(self, ids: Collection[int]) -> dict[int, str]:
        """Nombre completo de cada id pedido, como {id: nombre}; los ids que no existen se omiten.

        Solo lee id y nombre_completo (nunca la clave): sirve para mostrar quien hizo algo sin
        dar acceso al resto de los datos del usuario.
        """
        unicos = sorted(set(ids))
        if not unicos:
            return {}
        # Al texto de la consulta solo se agregan marcadores "?"; los valores viajan aparte,
        # como parametros. Por eso se silencia S608 (aviso de SQL armado con texto).
        marcadores = ", ".join("?" * len(unicos))
        consulta = f"SELECT id, nombre_completo FROM usuario WHERE id IN ({marcadores})"  # noqa: S608
        return {
            fila["id"]: fila["nombre_completo"] for fila in self._conexion.execute(consulta, unicos)
        }

    def contar(self) -> int:
        return self._conexion.execute("SELECT COUNT(*) FROM usuario").fetchone()[0]
