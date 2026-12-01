import sqlite3

TABLA_ROL = """
CREATE TABLE rol (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE CHECK (length(nombre) BETWEEN 1 AND 30)
)
"""

TABLA_USUARIO = """
CREATE TABLE usuario (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE CHECK (length(username) BETWEEN 3 AND 30),
    nombre_completo TEXT NOT NULL CHECK (length(nombre_completo) BETWEEN 1 AND 100),
    password_hash TEXT NOT NULL CHECK (length(password_hash) > 0),
    password_salt TEXT NOT NULL CHECK (length(password_salt) > 0),
    rol_id INTEGER NOT NULL REFERENCES rol (id),
    activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    debe_cambiar_clave INTEGER NOT NULL DEFAULT 1 CHECK (debe_cambiar_clave IN (0, 1))
)
"""

TABLA_TIPO_DOC = """
CREATE TABLE tipo_doc (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (length(nombre) BETWEEN 1 AND 50),
    activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1))
)
"""

TABLA_REGISTRO_DOC = """
CREATE TABLE registro_doc (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo_doc_id INTEGER NOT NULL REFERENCES tipo_doc (id),
    indicativo TEXT NOT NULL CHECK (length(indicativo) BETWEEN 1 AND 100),
    fecha_doc TEXT NOT NULL CHECK (date(fecha_doc) IS fecha_doc),
    anio INTEGER GENERATED ALWAYS AS (CAST(substr(fecha_doc, 1, 4) AS INTEGER)) STORED,
    asunto TEXT NOT NULL CHECK (length(asunto) BETWEEN 1 AND 2000),
    asunto_busqueda TEXT NOT NULL,
    folio TEXT NOT NULL DEFAULT '' CHECK (length(folio) <= 100),
    anulado INTEGER NOT NULL DEFAULT 0 CHECK (anulado IN (0, 1)),
    anulado_por INTEGER REFERENCES usuario (id),
    anulado_en TEXT,
    motivo_anulacion TEXT,
    creado_por INTEGER NOT NULL REFERENCES usuario (id),
    creado_en TEXT NOT NULL,
    modificado_por INTEGER REFERENCES usuario (id),
    modificado_en TEXT,
    CHECK (
        (anulado = 1
            AND anulado_por IS NOT NULL
            AND anulado_en IS NOT NULL
            AND motivo_anulacion IS NOT NULL
            AND length(motivo_anulacion) BETWEEN 5 AND 500)
        OR
        (anulado = 0
            AND anulado_por IS NULL
            AND anulado_en IS NULL
            AND motivo_anulacion IS NULL)
    )
)
"""

TABLA_BITACORA_ACCESO = """
CREATE TABLE bitacora_acceso (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER REFERENCES usuario (id),
    username_intentado TEXT NOT NULL CHECK (length(username_intentado) <= 100),
    evento TEXT NOT NULL CHECK (evento IN (
        'LOGIN_OK', 'LOGIN_FALLIDO', 'BLOQUEO', 'LOGOUT', 'SESION_EXPIRADA', 'CAMBIO_CLAVE'
    )),
    fecha_hora TEXT NOT NULL
)
"""

INDICES = (
    "CREATE INDEX idx_registro_doc_fecha ON registro_doc (fecha_doc DESC, id DESC)",
    "CREATE INDEX idx_registro_doc_anio ON registro_doc (anio)",
    "CREATE INDEX idx_registro_doc_tipo ON registro_doc (tipo_doc_id)",
    "CREATE INDEX idx_bitacora_acceso_fecha ON bitacora_acceso (fecha_hora DESC)",
)

# Defensa en profundidad: la base de datos tambien impide eliminar datos
# y alterar la bitacora, aunque el codigo de la aplicacion falle.
DISPARADORES = (
    """
    CREATE TRIGGER no_eliminar_rol BEFORE DELETE ON rol
    BEGIN SELECT RAISE(ABORT, 'No se permite eliminar roles'); END
    """,
    """
    CREATE TRIGGER no_eliminar_usuario BEFORE DELETE ON usuario
    BEGIN SELECT RAISE(ABORT, 'No se permite eliminar usuarios'); END
    """,
    """
    CREATE TRIGGER no_eliminar_tipo_doc BEFORE DELETE ON tipo_doc
    BEGIN SELECT RAISE(ABORT, 'No se permite eliminar tipos de documento'); END
    """,
    """
    CREATE TRIGGER no_eliminar_registro_doc BEFORE DELETE ON registro_doc
    BEGIN SELECT RAISE(ABORT, 'No se permite eliminar documentos'); END
    """,
    """
    CREATE TRIGGER no_eliminar_bitacora_acceso BEFORE DELETE ON bitacora_acceso
    BEGIN SELECT RAISE(ABORT, 'La bitacora no se puede eliminar'); END
    """,
    """
    CREATE TRIGGER no_modificar_bitacora_acceso BEFORE UPDATE ON bitacora_acceso
    BEGIN SELECT RAISE(ABORT, 'La bitacora no se puede modificar'); END
    """,
)

ESQUEMA_V1 = (
    TABLA_ROL,
    TABLA_USUARIO,
    TABLA_TIPO_DOC,
    TABLA_REGISTRO_DOC,
    TABLA_BITACORA_ACCESO,
    *INDICES,
    *DISPARADORES,
)


def crear_esquema(conexion: sqlite3.Connection) -> None:
    for sentencia in ESQUEMA_V1:
        conexion.execute(sentencia)
