import sqlite3
from datetime import datetime, timedelta

import pytest

from registerdoc.db.migraciones import abrir_base_datos
from registerdoc.domain.evento_acceso import EventoAcceso, TipoEvento
from registerdoc.domain.rol import Rol
from registerdoc.domain.usuario import Usuario
from registerdoc.repositories.bitacora_repositorio import BitacoraRepositorio, PaginaEventos
from registerdoc.repositories.usuario_repositorio import UsuarioRepositorio

BASE = datetime(2026, 3, 10, 9, 0, 0)


@pytest.fixture
def conexion():
    return abrir_base_datos()


@pytest.fixture
def usuario_id(conexion):
    ana = Usuario("ana", "Ana Perez", Rol.REGISTRADOR, "hash", "sal")
    return UsuarioRepositorio(conexion).crear(ana).id


@pytest.fixture
def repo(conexion):
    return BitacoraRepositorio(conexion)


def evento(tipo=TipoEvento.LOGIN_FALLIDO, username="ana", minutos=0, **extra):
    return EventoAcceso(tipo, username, BASE + timedelta(minutes=minutos), **extra)


def test_una_base_nueva_tiene_la_bitacora_vacia(repo):
    pagina = repo.listar()
    assert pagina.eventos == []
    assert pagina.total == 0
    assert pagina.total_paginas == 1


def test_registrar_asigna_id_y_se_lee_igual(repo, usuario_id):
    registrado = repo.registrar(evento(TipoEvento.LOGIN_OK, usuario_id=usuario_id))
    assert registrado.id is not None
    assert repo.listar().eventos == [registrado]


def test_un_intento_de_un_usuario_inexistente_se_registra_sin_usuario_id(repo):
    registrado = repo.registrar(evento(username="NoExiste"))
    leido = repo.listar().eventos[0]
    assert leido.usuario_id is None
    assert leido.username_intentado == "noexiste"
    assert leido == registrado


def test_un_username_larguisimo_no_rompe_el_registro(repo):
    repo.registrar(evento(username="x" * 5000))
    assert len(repo.listar().eventos[0].username_intentado) == 100


def test_registrar_con_usuario_id_inexistente_falla(repo):
    with pytest.raises(sqlite3.IntegrityError):
        repo.registrar(evento(usuario_id=999))


@pytest.mark.parametrize("tipo", list(TipoEvento))
def test_todos_los_tipos_de_evento_los_acepta_la_base(repo, tipo):
    repo.registrar(evento(tipo))
    assert repo.listar().eventos[0].evento is tipo


def test_listar_ordena_del_mas_reciente_al_mas_antiguo_y_desempata_por_id(repo):
    repo.registrar(evento(username="viejo", minutos=0))
    repo.registrar(evento(username="medio-a", minutos=5))
    repo.registrar(evento(username="medio-b", minutos=5))
    repo.registrar(evento(username="nuevo", minutos=10))

    nombres = [e.username_intentado for e in repo.listar().eventos]
    assert nombres == ["nuevo", "medio-b", "medio-a", "viejo"]


def test_el_orden_funciona_con_y_sin_microsegundos(repo):
    exacto = EventoAcceso(TipoEvento.LOGIN_OK, "a", datetime(2026, 3, 10, 9, 0, 0))
    con_micro = EventoAcceso(TipoEvento.LOGIN_OK, "b", datetime(2026, 3, 10, 9, 0, 0, 500))
    repo.registrar(con_micro)
    repo.registrar(exacto)
    assert [e.username_intentado for e in repo.listar().eventos] == ["b", "a"]


def test_paginacion_de_25_en_25_sin_repetir_ni_perder(repo):
    for numero in range(60):
        repo.registrar(evento(minutos=numero))

    p1, p2, p3 = (repo.listar(pagina=n) for n in (1, 2, 3))
    assert (len(p1.eventos), len(p2.eventos), len(p3.eventos)) == (25, 25, 10)
    assert p1.total == 60
    assert p1.total_paginas == 3
    ids = [e.id for p in (p1, p2, p3) for e in p.eventos]
    assert len(set(ids)) == 60
    assert ids == sorted(ids, reverse=True)
    assert repo.listar(pagina=4).eventos == []


def test_parametros_de_paginacion_invalidos_se_rechazan(repo):
    with pytest.raises(ValueError, match="1 o mayor"):
        repo.listar(pagina=0)
    with pytest.raises(ValueError, match="entre 1 y 100"):
        repo.listar(tamano=0)
    with pytest.raises(ValueError, match="entre 1 y 100"):
        repo.listar(tamano=101)


def test_contar_cuenta_todos_los_eventos(repo):
    repo.registrar(evento(TipoEvento.LOGIN_OK))
    repo.registrar(evento(TipoEvento.LOGOUT))
    assert repo.contar() == 2


def test_ultimos_fallidos_devuelve_los_mas_recientes_de_ese_usuario_primero(repo):
    repo.registrar(evento(TipoEvento.LOGIN_FALLIDO, "ana", minutos=1))
    repo.registrar(evento(TipoEvento.LOGIN_FALLIDO, "ana", minutos=2))
    repo.registrar(evento(TipoEvento.LOGIN_FALLIDO, "ana", minutos=3))
    repo.registrar(evento(TipoEvento.LOGIN_FALLIDO, "beto", minutos=9))  # otro usuario
    repo.registrar(evento(TipoEvento.LOGIN_OK, "ana", minutos=8))  # otro tipo de evento

    assert repo.ultimos_fallidos("ana", cantidad=10) == [
        BASE + timedelta(minutes=3),
        BASE + timedelta(minutes=2),
        BASE + timedelta(minutes=1),
    ]
    assert repo.ultimos_fallidos("ana", cantidad=2) == [
        BASE + timedelta(minutes=3),
        BASE + timedelta(minutes=2),
    ]
    assert repo.ultimos_fallidos("nadie", cantidad=5) == []


def test_ultimos_fallidos_despues_de_un_evento_usa_el_orden_real_aunque_la_hora_sea_igual(repo):
    repo.registrar(evento(TipoEvento.LOGIN_FALLIDO, "ana"))
    corte = repo.registrar(evento(TipoEvento.LOGIN_OK, "ana"))  # misma hora que todo lo demas
    repo.registrar(evento(TipoEvento.LOGIN_FALLIDO, "ana"))
    repo.registrar(evento(TipoEvento.LOGIN_FALLIDO, "ana"))

    assert len(repo.ultimos_fallidos("  ANA ", cantidad=10)) == 3
    assert len(repo.ultimos_fallidos("ana", cantidad=10, despues_del_evento=corte.id)) == 2


def test_ultimo_evento_devuelve_el_mas_reciente_entre_los_tipos_pedidos(repo):
    repo.registrar(evento(TipoEvento.LOGIN_OK, "ana", minutos=1))
    cambio = repo.registrar(evento(TipoEvento.CAMBIO_CLAVE, "ana", minutos=5))
    repo.registrar(evento(TipoEvento.LOGIN_FALLIDO, "ana", minutos=9))
    repo.registrar(evento(TipoEvento.LOGIN_OK, "beto", minutos=20))

    pedidos = {TipoEvento.LOGIN_OK, TipoEvento.CAMBIO_CLAVE}
    assert repo.ultimo_evento("ana", pedidos) == cambio
    assert repo.ultimo_evento("  ANA ", {TipoEvento.LOGIN_OK}).evento is TipoEvento.LOGIN_OK
    assert repo.ultimo_evento("nadie", pedidos) is None
    assert repo.ultimo_evento("ana", set()) is None


def test_la_bitacora_no_se_puede_modificar_ni_eliminar_por_sql(repo, conexion):
    repo.registrar(evento())
    with pytest.raises(sqlite3.IntegrityError):
        conexion.execute("UPDATE bitacora_acceso SET evento = 'LOGIN_OK'")
    with pytest.raises(sqlite3.IntegrityError):
        conexion.execute("DELETE FROM bitacora_acceso")


def test_pagina_eventos_calcula_el_total_de_paginas():
    assert PaginaEventos([], total=0, pagina=1, tamano=20).total_paginas == 1
    assert PaginaEventos([], total=40, pagina=1, tamano=20).total_paginas == 2
    assert PaginaEventos([], total=41, pagina=1, tamano=20).total_paginas == 3
