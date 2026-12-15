import sqlite3

import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.errores import RegistroDuplicadoError, RegistroNoEncontradoError
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio


@pytest.fixture
def conexion():
    return abrir_base_datos()


@pytest.fixture
def repo(conexion):
    return UsuarioRepositorio(conexion)


def nuevo(username="ana", rol=Rol.REGISTRADOR, **extra):
    return Usuario(
        username=username,
        nombre_completo="Ana Perez",
        rol=rol,
        password_hash="hash-de-prueba",
        password_salt="sal-de-prueba",
        **extra,
    )


def test_una_base_nueva_no_tiene_usuarios(repo):
    assert repo.contar() == 0
    assert repo.listar() == []


def test_crear_asigna_id_y_se_puede_leer_completo(repo):
    ana = repo.crear(nuevo())
    assert ana.id is not None
    leido = repo.obtener_por_id(ana.id)
    assert leido == ana
    assert leido.password_hash == "hash-de-prueba"
    assert leido.password_salt == "sal-de-prueba"
    assert leido.rol is Rol.REGISTRADOR
    assert leido.activo is True
    assert leido.debe_cambiar_clave is True


def test_crear_con_username_repetido_falla(repo):
    repo.crear(nuevo("ana"))
    with pytest.raises(RegistroDuplicadoError):
        repo.crear(nuevo("ANA"))


def test_obtener_por_username_ignora_mayusculas_y_espacios(repo):
    ana = repo.crear(nuevo("ana"))
    assert repo.obtener_por_username("  ANA ").id == ana.id
    assert repo.obtener_por_username("nadie") is None


def test_el_username_con_comillas_no_inyecta_sql(repo):
    repo.crear(nuevo("ana"))
    assert repo.obtener_por_username("' OR '1'='1") is None


def test_obtener_un_id_inexistente_devuelve_none(repo):
    assert repo.obtener_por_id(999) is None


def test_actualizar_perfil_cambia_nombre_rol_y_estado(repo):
    ana = repo.crear(nuevo())
    ana.nombre_completo = "Ana Maria Perez"
    ana.rol = Rol.ADMIN
    ana.activo = False
    repo.actualizar_perfil(ana)

    leido = repo.obtener_por_id(ana.id)
    assert leido.nombre_completo == "Ana Maria Perez"
    assert leido.rol is Rol.ADMIN
    assert leido.activo is False


def test_actualizar_perfil_no_toca_la_clave_ni_el_usuario(repo):
    ana = repo.crear(nuevo())
    ana.password_hash = "otro-hash"
    ana.username = "otro"
    repo.actualizar_perfil(ana)

    leido = repo.obtener_por_id(ana.id)
    assert leido.password_hash == "hash-de-prueba"
    assert leido.username == "ana"


def test_actualizar_perfil_de_usuario_sin_guardar_o_inexistente_falla(repo):
    with pytest.raises(ValueError, match="aun no fue guardado"):
        repo.actualizar_perfil(nuevo())
    fantasma = nuevo("fantasma")
    fantasma.id = 999
    with pytest.raises(RegistroNoEncontradoError):
        repo.actualizar_perfil(fantasma)


def test_cambiar_clave_guarda_hash_y_sal_nuevos_y_el_indicador(repo):
    ana = repo.crear(nuevo())
    repo.cambiar_clave(ana.id, "hash-nuevo", "sal-nueva", debe_cambiar_clave=False)

    leido = repo.obtener_por_id(ana.id)
    assert leido.password_hash == "hash-nuevo"
    assert leido.password_salt == "sal-nueva"
    assert leido.debe_cambiar_clave is False


def test_cambiar_clave_rechaza_valores_vacios_y_usuarios_inexistentes(repo):
    ana = repo.crear(nuevo())
    with pytest.raises(ValueError):
        repo.cambiar_clave(ana.id, "", "sal", debe_cambiar_clave=False)
    with pytest.raises(ValueError):
        repo.cambiar_clave(ana.id, "hash", "", debe_cambiar_clave=False)
    with pytest.raises(RegistroNoEncontradoError):
        repo.cambiar_clave(999, "hash", "sal", debe_cambiar_clave=False)


def test_listar_ordena_por_username_y_filtra_por_roles(repo):
    repo.crear(nuevo("carlos", Rol.REGISTRADOR))
    repo.crear(nuevo("beto", Rol.ADMIN))
    repo.crear(nuevo("ana", Rol.SISTEMAS))

    assert [u.username for u in repo.listar()] == ["ana", "beto", "carlos"]
    assert [u.username for u in repo.listar({Rol.REGISTRADOR})] == ["carlos"]
    assert [u.username for u in repo.listar({Rol.ADMIN, Rol.SISTEMAS})] == ["ana", "beto"]
    assert repo.listar(set()) == []


def test_un_admin_solo_ve_registradores_usando_puede_gestionar(repo):
    repo.crear(nuevo("carlos", Rol.REGISTRADOR))
    repo.crear(nuevo("beto", Rol.ADMIN))
    repo.crear(nuevo("ana", Rol.SISTEMAS))
    admin = nuevo("jefe", Rol.ADMIN)

    visibles = repo.listar({rol for rol in Rol if admin.puede_gestionar(rol)})
    assert [u.username for u in visibles] == ["carlos"]


def test_el_hash_no_aparece_en_el_repr_del_usuario_leido(repo):
    ana = repo.crear(nuevo())
    texto = repr(repo.obtener_por_id(ana.id))
    assert "hash-de-prueba" not in texto
    assert "sal-de-prueba" not in texto


def test_no_se_puede_eliminar_un_usuario_aunque_se_intente_por_sql(conexion, repo):
    repo.crear(nuevo())
    with pytest.raises(sqlite3.IntegrityError):
        conexion.execute("DELETE FROM usuario WHERE username = 'ana'")


# --- nombres_por_ids ---


def test_nombres_por_ids_devuelve_el_nombre_de_cada_id_y_omite_los_inexistentes(repo):
    ana = repo.crear(nuevo("ana"))
    beto = repo.crear(
        Usuario("beto", "Beto Rios", Rol.ADMIN, "hash-de-prueba", "sal-de-prueba", activo=False)
    )
    assert repo.nombres_por_ids([ana.id, beto.id, 999]) == {
        ana.id: "Ana Perez",
        beto.id: "Beto Rios",  # un usuario desactivado conserva su nombre
    }


def test_nombres_por_ids_sin_ids_no_consulta_la_base(repo, conexion):
    consultas = []
    conexion.set_trace_callback(consultas.append)
    assert repo.nombres_por_ids([]) == {}
    assert consultas == []


def test_nombres_por_ids_usa_ids_unicos_y_solo_lee_id_y_nombre(repo, conexion):
    ana = repo.crear(nuevo("ana"))
    consultas = []
    conexion.set_trace_callback(consultas.append)

    assert repo.nombres_por_ids([ana.id, ana.id, ana.id]) == {ana.id: "Ana Perez"}

    conexion.set_trace_callback(None)
    assert len(consultas) == 1
    consulta = " ".join(consultas[0].split())
    assert consulta.startswith("SELECT id, nombre_completo FROM usuario WHERE id IN (")
    # El rastro muestra la consulta ya con los valores: un solo id, aunque se pidio tres veces.
    assert consulta.endswith(f"IN ({ana.id})")
    assert "password" not in consulta
    assert "*" not in consulta


def test_nombres_por_ids_no_se_deja_inyectar_sql(repo):
    ana = repo.crear(nuevo("ana"))
    # El texto viaja como un valor mas (no como SQL), asi que no coincide con ningun id.
    assert repo.nombres_por_ids([f"{ana.id}) OR (1=1"]) == {}
