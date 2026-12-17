MARGEN_PANTALLA = 40


def calcular_geometria(
    ancho_pantalla: int, alto_pantalla: int, ancho: int, alto: int, margen: int = MARGEN_PANTALLA
) -> str:
    """Texto de geometria de Tk ("ANCHOxALTO+X+Y") para una ventana centrada en la pantalla.

    Si la pantalla es mas chica que la ventana, la ventana se reduce para que quepa
    (dejando un margen para la barra de tareas y los bordes).
    """
    ancho = min(ancho, max(1, ancho_pantalla - margen))
    alto = min(alto, max(1, alto_pantalla - margen))
    x = max(0, _centrado(ancho_pantalla, ancho))
    y = max(0, _centrado(alto_pantalla, alto))
    return f"{ancho}x{alto}+{x}+{y}"


def centrar_sobre_padre(
    padre: tuple[int, int, int, int],
    ventana: tuple[int, int],
    pantalla: tuple[int, int],
) -> tuple[int, int]:
    """Posicion (x, y) para centrar una ventana sobre su ventana padre sin salirse de la pantalla.

    `padre` es (x, y, ancho, alto); `ventana` y `pantalla` son (ancho, alto). Si centrada se
    saldria por un borde, se corre hacia adentro; si es mas grande que la pantalla, queda en 0.
    x e y nunca son negativos.
    """
    padre_x, padre_y, padre_ancho, padre_alto = padre
    ancho, alto = ventana
    ancho_pantalla, alto_pantalla = pantalla
    x = _dentro(padre_x + _centrado(padre_ancho, ancho), ancho, ancho_pantalla)
    y = _dentro(padre_y + _centrado(padre_alto, alto), alto, alto_pantalla)
    return x, y


def _centrado(espacio: int, tamano: int) -> int:
    """Desplazamiento que deja `tamano` en el medio de `espacio` (negativo si no cabe)."""
    return (espacio - tamano) // 2


def _dentro(posicion: int, tamano: int, limite: int) -> int:
    """Corre `posicion` para que [posicion, posicion + tamano] quede dentro de [0, limite]."""
    return max(0, min(posicion, limite - tamano))
