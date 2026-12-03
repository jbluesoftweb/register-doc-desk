from datetime import datetime

import pytest

from registerdoc.domain.evento_acceso import (
    USERNAME_INTENTADO_MAXIMO,
    EventoAcceso,
    TipoEvento,
)

AHORA = datetime(2026, 3, 10, 9, 30, 15)


def test_el_username_intentado_se_normaliza_como_el_de_usuario():
    evento = EventoAcceso(TipoEvento.LOGIN_FALLIDO, "  ANA  ", AHORA)
    assert evento.username_intentado == "ana"


def test_un_username_intentado_larguisimo_se_recorta():
    evento = EventoAcceso(TipoEvento.LOGIN_FALLIDO, "x" * 5000, AHORA)
    assert len(evento.username_intentado) == USERNAME_INTENTADO_MAXIMO


def test_un_username_vacio_o_raro_se_acepta_porque_es_lo_que_escribio_un_desconocido():
    assert EventoAcceso(TipoEvento.LOGIN_FALLIDO, "", AHORA).username_intentado == ""
    raro = EventoAcceso(TipoEvento.LOGIN_FALLIDO, "' OR 1=1 --", AHORA)
    assert raro.username_intentado == "' or 1=1 --"


def test_el_evento_debe_ser_de_la_enumeracion():
    with pytest.raises(TypeError, match="TipoEvento"):
        EventoAcceso("LOGIN_OK", "ana", AHORA)


def test_la_fecha_debe_ser_datetime():
    with pytest.raises(TypeError, match="datetime"):
        EventoAcceso(TipoEvento.LOGIN_OK, "ana", "2026-03-10")


def test_por_defecto_no_tiene_usuario_ni_id():
    evento = EventoAcceso(TipoEvento.LOGIN_FALLIDO, "nadie", AHORA)
    assert evento.usuario_id is None
    assert evento.id is None
