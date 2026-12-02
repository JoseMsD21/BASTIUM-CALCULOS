"""Cliente HTTP JSON mínimo con la biblioteca estándar (sin `requests` ni SDKs de terceros).

Reintenta ante 429 y 5xx con espera exponencial; nunca registra las llaves de API.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from bastium.agentes.base import ErrorProveedor

Transporte = Callable[[str, dict[str, str], bytes | None, float, str], tuple[int, bytes]]


def transporte_urllib(url: str, cabeceras: dict[str, str], cuerpo: bytes | None,
                      espera: float, metodo: str = "POST") -> tuple[int, bytes]:
    peticion = urllib.request.Request(url, data=cuerpo, headers=cabeceras, method=metodo)
    try:
        with urllib.request.urlopen(peticion, timeout=espera) as respuesta:
            return respuesta.status, respuesta.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read() or b""
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ErrorProveedor(f"Sin conexión con el servicio: {exc}") from exc


def pedir_json(url: str, cuerpo: dict[str, Any] | None = None, *,
               cabeceras: dict[str, str] | None = None, metodo: str = "POST",
               espera: float = 60.0, reintentos: int = 2,
               transporte: Transporte = transporte_urllib,
               dormir: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    datos = None if cuerpo is None else json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
    encabezados = {"Content-Type": "application/json", "User-Agent": "Bastium/0.1"}
    encabezados |= cabeceras or {}
    ultimo_error = ""
    for intento in range(reintentos + 1):
        estado, contenido = transporte(url, encabezados, datos, espera, metodo)
        if 200 <= estado < 300:
            try:
                return json.loads(contenido.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ErrorProveedor("El servicio devolvió una respuesta que no es JSON.") from exc
        ultimo_error = contenido.decode("utf-8", "replace")[:300]
        if estado in (429, 500, 502, 503, 504) and intento < reintentos:
            dormir(2 ** intento)
            continue
        break
    raise ErrorProveedor(f"El servicio respondió {estado}: {ultimo_error}",
                         detalle={"estado": estado})
