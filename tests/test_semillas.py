from registerdoc.db.migraciones import abrir_base_datos, migrar
from registerdoc.domain.rol import Rol


def test_los_roles_de_la_base_coinciden_con_la_enumeracion():
    conexion = abrir_base_datos()
    filas = conexion.execute("SELECT id, nombre FROM rol ORDER BY id").fetchall()
    assert [(fila["id"], fila["nombre"]) for fila in filas] == [(r.value, r.name) for r in Rol]


def test_los_tipos_iniciales_son_oficio_e_informe_y_estan_activos():
    conexion = abrir_base_datos()
    filas = conexion.execute("SELECT nombre, activo FROM tipo_doc ORDER BY id").fetchall()
    assert [(fila["nombre"], fila["activo"]) for fila in filas] == [("Oficio", 1), ("Informe", 1)]


def test_no_hay_usuarios_ni_documentos_al_inicio():
    conexion = abrir_base_datos()
    assert conexion.execute("SELECT COUNT(*) FROM usuario").fetchone()[0] == 0
    assert conexion.execute("SELECT COUNT(*) FROM registro_doc").fetchone()[0] == 0


def test_los_cambios_del_usuario_no_se_pisan_al_volver_a_abrir():
    conexion = abrir_base_datos()
    conexion.execute("UPDATE tipo_doc SET nombre = 'Oficio Multiple' WHERE nombre = 'Oficio'")
    conexion.execute("UPDATE tipo_doc SET activo = 0 WHERE nombre = 'Informe'")
    conexion.commit()

    migrar(conexion)

    filas = conexion.execute("SELECT nombre, activo FROM tipo_doc ORDER BY id").fetchall()
    assert [(fila["nombre"], fila["activo"]) for fila in filas] == [
        ("Oficio Multiple", 1),
        ("Informe", 0),
    ]
