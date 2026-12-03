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
    x = max(0, (ancho_pantalla - ancho) // 2)
    y = max(0, (alto_pantalla - alto) // 2)
    return f"{ancho}x{alto}+{x}+{y}"
