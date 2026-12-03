import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

NOMBRE_ARCHIVO_REGISTRO = "registerdoc.log"
TAMANO_MAXIMO_BYTES = 1_000_000
ARCHIVOS_ANTERIORES = 3


def configurar_registro(carpeta: Path) -> logging.Handler:
    """Hace que los mensajes de la aplicacion se guarden en un archivo dentro de `carpeta`.

    El archivo rota solo: al llegar a 1 MB se archiva y se conservan los 3 anteriores, asi
    que nunca crece sin limite. Devuelve el manejador creado (las pruebas lo quitan al terminar).
    Regla del proyecto: jamas se escribe aqui una contrasena ni un hash.
    """
    carpeta.mkdir(parents=True, exist_ok=True)
    manejador = RotatingFileHandler(
        carpeta / NOMBRE_ARCHIVO_REGISTRO,
        maxBytes=TAMANO_MAXIMO_BYTES,
        backupCount=ARCHIVOS_ANTERIORES,
        encoding="utf-8",
    )
    manejador.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    registrador = logging.getLogger("registerdoc")
    registrador.setLevel(logging.INFO)
    registrador.addHandler(manejador)
    return manejador
