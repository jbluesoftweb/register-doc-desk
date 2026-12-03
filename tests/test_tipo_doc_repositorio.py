import sqlite3

import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.tipo_doc import TipoDoc
from registerdoc.repositories.errores import RegistroDuplicadoError, RegistroNoEncontradoError
from registerdoc.repositories.tipo_doc_repositorio import TipoDocRepositorio


@pytest.fixture
def conexion():
    return abrir_base_datos()


@pytest.fixture
def repo(conexion):
    return TipoDocRepositorio(conexion)


def test_listar_devuelve_los_tipos_semilla_ordenados_por_nombre(repo):
    assert [t.nombre for t in repo.listar()] == ["Informe", "Oficio"]


def test_crear_asigna_id_y_se_puede_leer(repo):
    carta = repo.crear(TipoDoc(nombre="Carta"))
    assert carta.id is not None
    leido = repo.obtener_por_id(carta.id)
    assert leido == TipoDoc(nombre="Carta", activo=True, id=carta.id)


def test_crear_con_nombre_repetido_ignorando_mayusculas_falla(repo):
    with pytest.raises(RegistroDuplicadoError):
        repo.crear(TipoDoc(nombre="OFICIO"))


def test_actualizar_cambia_nombre_y_estado(repo):
    oficio = next(t for t in repo.listar() if t.nombre == "Oficio")
    oficio.nombre = "Oficio Multiple"
    oficio.activo = False
    repo.actualizar(oficio)
    assert repo.obtener_por_id(oficio.id) == oficio


def test_actualizar_a_un_nombre_existente_falla(repo):
    informe = next(t for t in repo.listar() if t.nombre == "Informe")
    informe.nombre = "oficio"
    with pytest.raises(RegistroDuplicadoError):
        repo.actualizar(informe)


def test_actualizar_un_tipo_sin_guardar_falla(repo):
    with pytest.raises(ValueError, match="aun no fue guardado"):
        repo.actualizar(TipoDoc(nombre="Nuevo"))


def test_actualizar_un_id_inexistente_falla(repo):
    with pytest.raises(RegistroNoEncontradoError):
        repo.actualizar(TipoDoc(nombre="Fantasma", id=999))


def test_obtener_un_id_inexistente_devuelve_none(repo):
    assert repo.obtener_por_id(999) is None


def test_listar_solo_activos_oculta_los_desactivados(repo):
    informe = next(t for t in repo.listar() if t.nombre == "Informe")
    informe.activo = False
    repo.actualizar(informe)
    assert [t.nombre for t in repo.listar(solo_activos=True)] == ["Oficio"]
    assert len(repo.listar()) == 2


def test_el_repositorio_no_hace_commit(tmp_path):
    ruta = tmp_path / "datos.db"
    conexion = abrir_base_datos(ruta)
    TipoDocRepositorio(conexion).crear(TipoDoc(nombre="Carta"))
    conexion.close()  # sin commit: el cambio se pierde

    nueva = abrir_base_datos(ruta)
    assert [t.nombre for t in TipoDocRepositorio(nueva).listar()] == ["Informe", "Oficio"]
    nueva.close()


def test_no_se_puede_eliminar_un_tipo_aunque_se_intente_por_sql(conexion):
    with pytest.raises(sqlite3.IntegrityError):
        conexion.execute("DELETE FROM tipo_doc WHERE nombre = 'Oficio'")
