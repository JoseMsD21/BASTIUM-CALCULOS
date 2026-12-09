"""Llave de los respaldos cifrados (Sprint 131, bloque P; decisión de José del 09/12/2026).

- Una llave de 256 bits al azar por despacho. Cifra los respaldos (AES-GCM, `respaldo.py`).
- En el equipo se guarda protegida con la cuenta de Windows (DPAPI): solo esa cuenta, en ese
  equipo, la puede leer, y la copia diaria corre sin que nadie escriba nada.
- Se entrega UNA sola vez como clave de recuperación, para imprimir y guardar: con ella se
  restaura en otro equipo o si se pierde la cuenta de Windows.
- Mac y Linux (Llavero) quedan para cuando haga falta, con la misma interfaz `AlmacenLlave`.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
import sys
from pathlib import Path
from typing import Protocol

from app.gestor.nucleo.errores import DatoInvalido, ServicioNoDisponible

LARGO_LLAVE = 32
ARCHIVO_LLAVE = "llave_respaldos.dpapi"
# Ata la llave guardada a este uso: otro programa de la misma cuenta que llame a DPAPI sin
# esta entropía no la puede descifrar.
_ENTROPIA = b"bastium-gestor-respaldos-v1"
# Letras que se confunden al copiar a mano una clave impresa (base32 no usa 0, 1 ni 8).
_CONFUSIONES = str.maketrans({"0": "O", "1": "I", "8": "B"})


def generar_llave() -> bytes:
    return secrets.token_bytes(LARGO_LLAVE)


def _control(llave: bytes) -> str:
    return base64.b32encode(hashlib.sha256(llave).digest()[:3]).decode("ascii")[:4]


def a_clave_recuperacion(llave: bytes) -> str:
    """La llave en grupos de 4 letras y números, con 4 de control al final para detectar
    errores de copia: `ABCD-EFGH-…-XYZW`."""
    if len(llave) != LARGO_LLAVE:
        raise DatoInvalido("La llave de respaldos debe tener 32 bytes.")
    texto = base64.b32encode(llave).decode("ascii").rstrip("=") + _control(llave)
    return "-".join(texto[i : i + 4] for i in range(0, len(texto), 4))


def desde_clave_recuperacion(clave: str) -> bytes:
    limpio = "".join(c for c in clave.upper() if c.isalnum()).translate(_CONFUSIONES)
    cuerpo, control = limpio[:-4], limpio[-4:]
    try:
        llave = base64.b32decode(cuerpo + "=" * (-len(cuerpo) % 8))
    except ValueError as error:
        raise DatoInvalido("La clave de recuperación no es válida: revise cada grupo.") from error
    if len(llave) != LARGO_LLAVE or _control(llave) != control:
        raise DatoInvalido("La clave de recuperación no es válida: revise cada grupo.")
    return llave


class AlmacenLlave(Protocol):
    def leer(self) -> bytes | None: ...

    def guardar(self, llave: bytes) -> None: ...


class AlmacenEnMemoria:
    """Para pruebas y para restaurar con la clave de recuperación sin guardarla."""

    def __init__(self, llave: bytes | None = None) -> None:
        self._llave = llave

    def leer(self) -> bytes | None:
        return self._llave

    def guardar(self, llave: bytes) -> None:
        self._llave = llave


class AlmacenNoDisponible:
    """Equipos sin almacén seguro todavía (Mac y Linux): no hay respaldos cifrados."""

    MENSAJE = (
        "Los respaldos cifrados todavía solo funcionan en Windows: en Mac y Linux la llave se "
        "guardará en el Llavero del sistema (pendiente)."
    )

    def leer(self) -> bytes | None:
        return None

    def guardar(self, llave: bytes) -> None:
        raise ServicioNoDisponible(self.MENSAJE)


class AlmacenDPAPI:
    """La llave cifrada con DPAPI de Windows en un archivo de la carpeta de datos."""

    def __init__(self, ruta: Path) -> None:
        self.ruta = ruta

    def leer(self) -> bytes | None:
        if not self.ruta.exists():
            return None
        return _dpapi(self.ruta.read_bytes(), proteger=False)

    def guardar(self, llave: bytes) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.ruta.with_suffix(".tmp")
        temporal.write_bytes(_dpapi(llave, proteger=True))
        temporal.replace(self.ruta)


def almacen_del_equipo(carpeta_datos: Path) -> AlmacenLlave:
    if sys.platform.startswith("win"):
        return AlmacenDPAPI(carpeta_datos / ARCHIVO_LLAVE)
    return AlmacenNoDisponible()


def _dpapi(datos: bytes, *, proteger: bool) -> bytes:  # pragma: no cover - solo Windows
    """CryptProtectData / CryptUnprotectData de crypt32.dll (biblioteca estándar: ctypes)."""
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def blob(contenido: bytes) -> tuple[Blob, ctypes.Array]:
        memoria = ctypes.create_string_buffer(contenido, len(contenido))
        return Blob(len(contenido), ctypes.cast(memoria, ctypes.POINTER(ctypes.c_char))), memoria

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    funcion = crypt32.CryptProtectData if proteger else crypt32.CryptUnprotectData
    segundo = wintypes.LPCWSTR if proteger else ctypes.c_void_p
    funcion.argtypes = [
        ctypes.POINTER(Blob), segundo, ctypes.POINTER(Blob), ctypes.c_void_p,
        ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob),
    ]  # fmt: skip
    funcion.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    entrada, _m1 = blob(datos)
    entropia, _m2 = blob(_ENTROPIA)
    salida = Blob()
    descripcion = "Bastium: llave de respaldos" if proteger else None
    sin_ventanas = 0x1  # CRYPTPROTECT_UI_FORBIDDEN
    if not funcion(
        ctypes.byref(entrada), descripcion, ctypes.byref(entropia), None, None, sin_ventanas,
        ctypes.byref(salida),
    ):  # fmt: skip
        raise ServicioNoDisponible(
            "Windows no pudo leer la llave de respaldos de esta cuenta "
            f"(error {ctypes.get_last_error()}). Restaure con la clave de recuperación."
        )
    try:
        return ctypes.string_at(salida.pbData, salida.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(salida.pbData, ctypes.c_void_p))
