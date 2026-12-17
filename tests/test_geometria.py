import pytest

from registerdoc.ui.geometria import calcular_geometria, centrar_sobre_padre


@pytest.mark.parametrize(
    ("pantalla", "ventana", "esperado"),
    [
        ((1920, 1080), (1000, 650), "1000x650+460+215"),  # centrada
        ((1366, 768), (1000, 650), "1000x650+183+59"),  # laptop vieja: cabe
        ((800, 600), (1000, 650), "760x560+20+20"),  # pantalla chica: se reduce
        ((1000, 650), (1000, 650), "960x610+20+20"),  # justo: deja margen
    ],
)
def test_la_ventana_queda_centrada_y_cabe_en_la_pantalla(pantalla, ventana, esperado):
    assert calcular_geometria(*pantalla, *ventana) == esperado


def test_nunca_queda_con_posicion_negativa():
    geometria = calcular_geometria(100, 100, 1000, 1000)
    ancho_alto, x, y = geometria.split("+")
    assert int(x) >= 0 and int(y) >= 0
    assert all(int(n) >= 1 for n in ancho_alto.split("x"))


# --- centrar_sobre_padre ---

PANTALLA = (1920, 1080)


def test_centra_la_ventana_sobre_el_padre():
    # Padre de 1000x650 en (100, 50): su centro es (600, 375).
    assert centrar_sobre_padre((100, 50, 1000, 650), (600, 400), PANTALLA) == (300, 175)


def test_un_padre_pegado_a_la_esquina_superior_izquierda_no_deja_la_ventana_afuera():
    # Centrada quedaria en (-150, -100): se corre hasta el borde.
    assert centrar_sobre_padre((0, 0, 300, 200), (600, 400), PANTALLA) == (0, 0)


def test_un_padre_pegado_a_la_esquina_inferior_derecha_no_deja_la_ventana_afuera():
    # Centrada quedaria en (1770, 980), sobresaliendo: se corre para que quepa entera.
    assert centrar_sobre_padre((1770, 980, 600, 400), (600, 400), PANTALLA) == (1320, 680)


def test_una_ventana_mas_grande_que_la_pantalla_queda_en_cero():
    assert centrar_sobre_padre((0, 0, 1920, 1080), (2500, 1500), PANTALLA) == (0, 0)


def test_con_el_padre_maximizado_queda_en_el_centro_de_la_pantalla():
    assert centrar_sobre_padre((0, 0, 1920, 1080), (600, 400), PANTALLA) == (660, 340)


@pytest.mark.parametrize(
    "padre",
    [(-500, -500, 200, 200), (5000, 5000, 200, 200), (0, 0, 0, 0), (1900, 10, 20, 2000)],
)
def test_la_ventana_siempre_queda_completa_dentro_de_la_pantalla(padre):
    x, y = centrar_sobre_padre(padre, (600, 400), PANTALLA)
    assert 0 <= x <= 1920 - 600
    assert 0 <= y <= 1080 - 400
