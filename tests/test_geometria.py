import pytest

from registerdoc.ui.geometria import calcular_geometria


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
