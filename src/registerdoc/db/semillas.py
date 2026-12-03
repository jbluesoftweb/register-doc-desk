INSERTAR_ROLES = """
INSERT INTO rol (id, nombre) VALUES
    (1, 'REGISTRADOR'),
    (2, 'ADMIN'),
    (3, 'SISTEMAS')
"""

INSERTAR_TIPOS_DOC = """
INSERT INTO tipo_doc (nombre) VALUES
    ('Oficio'),
    ('Informe')
"""

# Migracion 2: datos iniciales. Se ejecuta una sola vez, al crear la base de datos.
# Por eso, si despues alguien renombra o desactiva "Oficio", no se vuelve a crear.
SEMILLAS_V2 = (INSERTAR_ROLES, INSERTAR_TIPOS_DOC)
