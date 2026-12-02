"""Abre BASTIUM sin ventana de consola (lo usa el acceso directo del instalador).

Sin consola, un error al arrancar no se vería: aquí se guarda en
%LOCALAPPDATA%\\BASTIUM\\bastium.log y se avisa con una ventana de Windows.
"""

import ctypes
import logging
import os
import sys
import traceback
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
CARPETA_REGISTRO = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "BASTIUM"


def _avisar(titulo: str, mensaje: str) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(None, mensaje, titulo, 0x10)
    except (AttributeError, OSError):
        pass


def _abrir() -> None:
    CARPETA_REGISTRO.mkdir(parents=True, exist_ok=True)
    registro = CARPETA_REGISTRO / "bastium.log"
    logging.basicConfig(
        filename=registro,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        encoding="utf-8",
    )
    os.chdir(RAIZ)
    sys.path.insert(0, str(RAIZ))
    try:
        import main

        main.main()
    except SystemExit:
        raise
    except Exception:
        logging.getLogger("bastium").error("Error al abrir BASTIUM:\n%s", traceback.format_exc())
        _avisar(
            "BASTIUM no pudo abrir",
            "BASTIUM se cerró por un error inesperado.\n\n"
            f"El detalle quedó guardado en:\n{registro}\n\n"
            "Envíe ese archivo a la persona encargada de soporte.",
        )
        sys.exit(1)


if __name__ == "__main__":
    _abrir()
