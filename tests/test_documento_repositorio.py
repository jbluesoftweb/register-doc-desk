import sqlite3
from datetime import date, datetime

import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.documento import Documento
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.documento_repositorio import (
    DocumentoRepositorio,
    FiltroDocumentos,
    PaginaDocumentos,
)
from registerdoc.repositories.errores import RegistroNoEncontradoError
from registerdoc.repositories.tipo_doc_repositorio import TipoDocRepositorio
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio

AHORA = datetime(2026, 3, 10, 9, 30, 15)


@pytest.fixture
def conexion():
    return abrir_base_datos()


@pytest.fixture
def usuario_id(conexion):
    ana = Usuario("ana", "Ana Perez", Rol.REGISTRADOR, "hash", "sal")
    return UsuarioRepositorio(conexion).crear(ana).id


@pytest.fixture
def ids_tipo(conexion):
    return {t.nombre: t.id for t in TipoDocRepositorio(conexion).listar()}


@pytest.fixture
def repo(conexion):
    return DocumentoRepositorio(conexion)


@pytest.fixture
def nuevo(usuario_id, ids_tipo):
    def construir(asunto="Solicitud de materiales", fecha=date(2026, 3, 1), **extra):
        datos = {
            "tipo_doc_id": ids_tipo["Oficio"],
            "indicativo": "OF-001",
            "fecha_doc": fecha,
            "asunto": asunto,
            "creado_por": usuario_id,
            "creado_en": AHORA,
        }
        datos.update(extra)
        return Documento(**datos)

    return construir


def asuntos(pagina):
    return [d.asunto for d in pagina.documentos]


def test_crear_asigna_id_y_se_lee_igual(repo, nuevo):
    doc = repo.crear(nuevo(folio="12 folios"))
    assert doc.id is not None
    assert repo.obtener_por_id(doc.id) == doc


def test_crear_sin_autor_o_fecha_de_creacion_falla(repo, nuevo):
    with pytest.raises(ValueError, match="quien lo creo"):
        repo.crear(nuevo(creado_por=None))
    with pytest.raises(ValueError, match="quien lo creo"):
        repo.crear(nuevo(creado_en=None))


def test_crear_con_tipo_inexistente_falla(repo, nuevo):
    with pytest.raises(sqlite3.IntegrityError):
        repo.crear(nuevo(tipo_doc_id=999))


def test_obtener_un_id_inexistente_devuelve_none(repo):
    assert repo.obtener_por_id(999) is None


def test_actualizar_datos_cambia_los_campos_editables(repo, nuevo, ids_tipo, usuario_id):
    doc = repo.crear(nuevo())
    doc.tipo_doc_id = ids_tipo["Informe"]
    doc.indicativo = "INF-9"
    doc.fecha_doc = date(2025, 12, 31)
    doc.asunto = "Informe de gestión"
    doc.folio = "3"
    doc.modificado_por = usuario_id
    doc.modificado_en = AHORA
    repo.actualizar_datos(doc)

    assert repo.obtener_por_id(doc.id) == doc
    assert repo.contar(FiltroDocumentos(texto="gestion")) == 1  # asunto_busqueda se recalculo


def test_actualizar_datos_no_toca_la_anulacion_ni_el_autor(repo, nuevo, usuario_id):
    doc = repo.crear(nuevo())
    doc.anular(usuario_id, "Error de digitacion", AHORA)
    doc.creado_por = None
    doc.indicativo = "OF-NUEVO"
    repo.actualizar_datos(doc)

    leido = repo.obtener_por_id(doc.id)
    assert leido.indicativo == "OF-NUEVO"
    assert leido.anulado is False
    assert leido.creado_por == usuario_id


def test_anular_y_des_anular_se_guardan(repo, nuevo, usuario_id):
    doc = repo.crear(nuevo())
    doc.anular(usuario_id, "Error de digitacion", AHORA)
    repo.actualizar_anulacion(doc)

    anulado = repo.obtener_por_id(doc.id)
    assert anulado.anulado is True
    assert anulado.anulado_por == usuario_id
    assert anulado.anulado_en == AHORA
    assert anulado.motivo_anulacion == "Error de digitacion"

    doc.des_anular(usuario_id, AHORA)
    repo.actualizar_anulacion(doc)
    restaurado = repo.obtener_por_id(doc.id)
    assert restaurado.anulado is False
    assert restaurado.motivo_anulacion is None


def test_actualizar_un_documento_sin_guardar_o_inexistente_falla(repo, nuevo):
    for metodo in (repo.actualizar_datos, repo.actualizar_anulacion):
        with pytest.raises(ValueError, match="aun no fue guardado"):
            metodo(nuevo())
        fantasma = nuevo()
        fantasma.id = 999
        with pytest.raises(RegistroNoEncontradoError):
            metodo(fantasma)


def test_buscar_ordena_por_fecha_reciente_y_desempata_por_id(repo, nuevo):
    repo.crear(nuevo("antiguo", date(2024, 1, 5)))
    repo.crear(nuevo("medio A", date(2025, 6, 1)))
    repo.crear(nuevo("medio B", date(2025, 6, 1)))
    repo.crear(nuevo("reciente", date(2026, 2, 1)))

    assert asuntos(repo.buscar()) == ["reciente", "medio B", "medio A", "antiguo"]


def test_paginacion_de_25_en_25_sin_repetir_ni_perder(repo, nuevo):
    for numero in range(60):
        repo.crear(nuevo(f"doc {numero:02d}", date(2026, 1, 1)))

    p1 = repo.buscar(pagina=1)
    p2 = repo.buscar(pagina=2)
    p3 = repo.buscar(pagina=3)

    assert (len(p1.documentos), len(p2.documentos), len(p3.documentos)) == (25, 25, 10)
    assert p1.total == 60
    assert p1.total_paginas == 3
    ids = [d.id for p in (p1, p2, p3) for d in p.documentos]
    assert len(set(ids)) == 60
    assert ids == sorted(ids, reverse=True)


def test_una_pagina_fuera_de_rango_viene_vacia_y_total_paginas_nunca_es_cero(repo, nuevo):
    assert repo.buscar().total_paginas == 1
    repo.crear(nuevo())
    fuera = repo.buscar(pagina=5)
    assert fuera.documentos == []
    assert fuera.total == 1


def test_filtro_por_anio(repo, nuevo):
    repo.crear(nuevo("de 2025", date(2025, 12, 31)))
    repo.crear(nuevo("de 2026", date(2026, 1, 1)))
    assert asuntos(repo.buscar(FiltroDocumentos(anio=2025))) == ["de 2025"]
    assert asuntos(repo.buscar(FiltroDocumentos(anio=2026))) == ["de 2026"]
    assert repo.buscar(FiltroDocumentos(anio=2000)).total == 0


def test_filtro_por_tipo(repo, nuevo, ids_tipo):
    repo.crear(nuevo("un oficio"))
    repo.crear(nuevo("un informe", tipo_doc_id=ids_tipo["Informe"]))
    pagina = repo.buscar(FiltroDocumentos(tipo_doc_id=ids_tipo["Informe"]))
    assert asuntos(pagina) == ["un informe"]


def test_busqueda_ignora_tildes_y_mayusculas_en_ambos_sentidos(repo, nuevo):
    repo.crear(nuevo("Resolución de contrato"))
    repo.crear(nuevo("Pedido de compra"))
    assert asuntos(repo.buscar(FiltroDocumentos(texto="RESOLUCION"))) == ["Resolución de contrato"]
    assert asuntos(repo.buscar(FiltroDocumentos(texto="resolución"))) == ["Resolución de contrato"]
    assert asuntos(repo.buscar(FiltroDocumentos(texto="compra"))) == ["Pedido de compra"]


def test_busqueda_con_varias_palabras_exige_todas_en_cualquier_orden(repo, nuevo):
    repo.crear(nuevo("Solicitud de materiales de oficina"))
    repo.crear(nuevo("Solicitud de vacaciones"))
    pagina = repo.buscar(FiltroDocumentos(texto="oficina solicitud"))
    assert asuntos(pagina) == ["Solicitud de materiales de oficina"]


def test_los_comodines_de_like_se_buscan_como_texto_normal(repo, nuevo):
    repo.crear(nuevo("Descuento 50% aprobado"))
    repo.crear(nuevo("Descuento 500 soles"))
    repo.crear(nuevo("Archivo_final"))
    repo.crear(nuevo("Archivo final"))
    assert asuntos(repo.buscar(FiltroDocumentos(texto="50%"))) == ["Descuento 50% aprobado"]
    assert asuntos(repo.buscar(FiltroDocumentos(texto="archivo_final"))) == ["Archivo_final"]


def test_un_texto_de_inyeccion_sql_no_hace_nada(repo, nuevo, conexion):
    repo.crear(nuevo())
    pagina = repo.buscar(FiltroDocumentos(texto="'; DROP TABLE registro_doc; --"))
    assert pagina.documentos == []
    assert conexion.execute("SELECT COUNT(*) FROM registro_doc").fetchone()[0] == 1


def test_los_filtros_se_combinan(repo, nuevo, ids_tipo):
    repo.crear(nuevo("pedido A", date(2025, 5, 1)))
    repo.crear(nuevo("pedido B", date(2026, 5, 1)))
    repo.crear(nuevo("pedido C", date(2026, 5, 2), tipo_doc_id=ids_tipo["Informe"]))
    filtro = FiltroDocumentos(anio=2026, tipo_doc_id=ids_tipo["Oficio"], texto="pedido")
    assert asuntos(repo.buscar(filtro)) == ["pedido B"]


def test_los_anulados_siempre_aparecen_en_la_busqueda(repo, nuevo, usuario_id):
    doc = repo.crear(nuevo("pedido anulado"))
    doc.anular(usuario_id, "Error de digitacion", AHORA)
    repo.actualizar_anulacion(doc)

    pagina = repo.buscar(FiltroDocumentos(texto="pedido"))
    assert [d.anulado for d in pagina.documentos] == [True]


def test_contar_usa_los_mismos_filtros_que_buscar(repo, nuevo):
    repo.crear(nuevo("uno", date(2025, 1, 1)))
    repo.crear(nuevo("dos", date(2026, 1, 1)))
    assert repo.contar() == 2
    assert repo.contar(FiltroDocumentos(anio=2026)) == 1


def test_parametros_de_paginacion_invalidos_se_rechazan(repo):
    with pytest.raises(ValueError, match="1 o mayor"):
        repo.buscar(pagina=0)
    with pytest.raises(ValueError, match="entre 1 y 100"):
        repo.buscar(tamano=0)
    with pytest.raises(ValueError, match="entre 1 y 100"):
        repo.buscar(tamano=101)
    with pytest.raises(ValueError, match="no puede superar"):
        repo.buscar(FiltroDocumentos(texto="x" * 201))


def test_pagina_documentos_calcula_el_total_de_paginas():
    assert PaginaDocumentos([], total=0, pagina=1, tamano=20).total_paginas == 1
    assert PaginaDocumentos([], total=20, pagina=1, tamano=20).total_paginas == 1
    assert PaginaDocumentos([], total=21, pagina=1, tamano=20).total_paginas == 2


def test_no_se_puede_eliminar_un_documento_aunque_se_intente_por_sql(repo, nuevo, conexion):
    repo.crear(nuevo())
    with pytest.raises(sqlite3.IntegrityError):
        conexion.execute("DELETE FROM registro_doc")
