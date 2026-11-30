"""Arranque amable de Bastium (Windows, macOS y Linux), solo con la biblioteca estándar.

Muestra una ventana sobria «Preparando Bastium…» mientras, la primera vez, crea el entorno e
instala lo necesario; las siguientes veces solo abre la aplicación. Nunca muestra la consola
ni mensajes técnicos: el detalle queda en `registros/arranque.log` de la carpeta del programa.

Uso: `pyw -3 scripts/arranque_bastium.py --app gestor|escritorio [--demo]`.
Si `tkinter` no está disponible, hace lo mismo en modo texto.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
VENV = RAIZ / ".venv"
REGISTRO = RAIZ / "logs" / "arranque.log"
ES_WINDOWS = os.name == "nt"
PY_VENV = VENV / ("Scripts/python.exe" if ES_WINDOWS else "bin/python")
PYW_VENV = VENV / ("Scripts/pythonw.exe" if ES_WINDOWS else "bin/python")
SIN_CONSOLA = 0x08000000 if ES_WINDOWS else 0  # CREATE_NO_WINDOW

APPS = {
    "gestor": {"requisitos": ["requirements-gestor.txt"],
               "prueba": "import starlette, jinja2, multipart, uvicorn, docx",
               "orden": ["-m", "bastium"]},
    "escritorio": {"requisitos": ["requirements.txt"],
                   "prueba": "import PySide6, sqlalchemy, docx, reportlab, holidays",
                   "orden": ["main.py"]},
}


def _log(texto: str) -> None:
    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    with REGISTRO.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {texto}\n")


def _correr(orden: list[str]) -> bool:
    _log("$ " + " ".join(orden))
    with REGISTRO.open("a", encoding="utf-8") as salida:
        proceso = subprocess.run(orden, cwd=RAIZ, stdout=salida, stderr=subprocess.STDOUT,
                                 creationflags=SIN_CONSOLA)
    return proceso.returncode == 0


def preparar(app: str, avisar) -> None:  # type: ignore[no-untyped-def]
    """Crea el entorno e instala dependencias solo si falta algo."""
    datos = APPS[app]
    if not PY_VENV.exists():
        avisar("Primera vez: preparando el espacio de trabajo…", 10)
        if not _correr([sys.executable.replace("pythonw", "python"), "-m", "venv", str(VENV)]):
            raise RuntimeError("No se pudo crear el entorno de Python.")
    if _correr([str(PY_VENV), "-c", datos["prueba"]]):
        return
    avisar("Instalando componentes (solo la primera vez, unos minutos)…", 35)
    _correr([str(PY_VENV), "-m", "pip", "install", "--upgrade", "pip", "-q"])
    for requisito in datos["requisitos"]:
        if not _correr([str(PY_VENV), "-m", "pip", "install", "--prefer-binary", "-q", "-r",
                        str(RAIZ / requisito)]):
            raise RuntimeError("No se pudieron instalar los componentes. Revise la conexión "
                               "a internet e intente de nuevo.")
    avisar("Componentes listos.", 80)


def abrir(app: str, demo: bool, avisar) -> None:  # type: ignore[no-untyped-def]
    orden = [str(PYW_VENV), *APPS[app]["orden"]]
    if app == "gestor" and demo:
        orden.append("demo")
    avisar("Abriendo Bastium…", 90)
    subprocess.Popen(orden, cwd=RAIZ, creationflags=SIN_CONSOLA,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if app == "gestor":  # esperar a que el servidor local responda
        for _ in range(60):
            try:
                urllib.request.urlopen("http://127.0.0.1:8765/salud", timeout=1)
                return
            except OSError:
                time.sleep(0.5)
    else:
        time.sleep(4)


def con_ventana(app: str, demo: bool) -> None:
    import tkinter as tk
    from tkinter import ttk

    raiz = tk.Tk()
    raiz.title("Bastium")
    raiz.configure(bg="#FAF9F6")
    raiz.resizable(False, False)
    ancho, alto = 420, 220
    x = (raiz.winfo_screenwidth() - ancho) // 2
    y = (raiz.winfo_screenheight() - alto) // 3
    raiz.geometry(f"{ancho}x{alto}+{x}+{y}")
    raiz.overrideredirect(True)
    marco = tk.Frame(raiz, bg="#FAF9F6", highlightbackground="#18181B", highlightthickness=1)
    marco.pack(fill="both", expand=True)
    tk.Label(marco, text="BASTIUM", font=("Garamond", 26), fg="#18181B",
             bg="#FAF9F6").pack(pady=(34, 0))
    tk.Label(marco, text="La ciencia de resolver lo complejo", font=("Garamond", 11, "italic"),
             fg="#52525B", bg="#FAF9F6").pack()
    lienzo = tk.Canvas(marco, width=120, height=10, bg="#FAF9F6", highlightthickness=0)
    lienzo.create_line(4, 6, 40, 4, 80, 7, 116, 5, smooth=True, fill="#C82E2E", width=2)
    lienzo.pack(pady=8)
    estado = tk.StringVar(value="Abriendo…")
    tk.Label(marco, textvariable=estado, font=("Segoe UI", 10), fg="#18181B",
             bg="#FAF9F6").pack()
    estilo = ttk.Style()
    estilo.theme_use("default")
    estilo.configure("B.Horizontal.TProgressbar", troughcolor="#E5E5E5", background="#18181B",
                     thickness=4)
    barra = ttk.Progressbar(marco, style="B.Horizontal.TProgressbar", length=280,
                            mode="determinate")
    barra.pack(pady=12)
    error: list[str] = []

    def avisar(texto: str, progreso: int) -> None:
        raiz.after(0, lambda: (estado.set(texto), barra.configure(value=progreso)))

    def trabajo() -> None:
        try:
            preparar(app, avisar)
            abrir(app, demo, avisar)
        except Exception as exc:  # se muestra en la ventana, sin traza técnica
            _log(f"ERROR: {exc!r}")
            error.append(str(exc))
        raiz.after(0, terminar)

    def terminar() -> None:
        if error:
            estado.set(error[0] + "\nDetalle en logs/arranque.log")
            barra.configure(value=0)
            raiz.overrideredirect(False)
            raiz.after(15000, raiz.destroy)
        else:
            barra.configure(value=100)
            raiz.after(600, raiz.destroy)

    threading.Thread(target=trabajo, daemon=True).start()
    raiz.mainloop()


def sin_ventana(app: str, demo: bool) -> None:
    def avisar(texto: str, progreso: int) -> None:
        print(texto)

    preparar(app, avisar)
    abrir(app, demo, avisar)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--app", choices=sorted(APPS), default="gestor")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    try:
        import tkinter  # noqa: F401
    except ImportError:
        sin_ventana(args.app, args.demo)
        return
    con_ventana(args.app, args.demo)


if __name__ == "__main__":
    main()
