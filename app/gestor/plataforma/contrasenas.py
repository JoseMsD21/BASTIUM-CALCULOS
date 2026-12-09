"""Contraseñas de los usuarios: se guarda solo una huella lenta (scrypt), nunca la contraseña.

Formato de la huella: `scrypt$n$r$p$sal$derivada` (sal y derivada en base64). Guardar los
parámetros en la huella permite subirlos más adelante sin invalidar las contraseñas que ya
existen: cada una se comprueba con los parámetros con que se creó.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

from app.gestor.nucleo.errores import DatoInvalido

MINIMO = 10
MAXIMO = 200
# Parámetros de scrypt: n=2^14, r=8 usa unos 16 MB y tarda decenas de milisegundos por intento.
_N, _R, _P = 2**14, 8, 1
_LARGO = 32
_ALFABETO_TEMPORAL = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"


def validar(clave: str, nombre: str = "") -> None:
    """Reglas mínimas: largo suficiente, no un solo carácter repetido, no el nombre."""
    if len(clave) < MINIMO:
        raise DatoInvalido(f"La contraseña debe tener al menos {MINIMO} caracteres.")
    if len(clave) > MAXIMO:
        raise DatoInvalido(f"La contraseña no puede pasar de {MAXIMO} caracteres.")
    if len(set(clave)) < 4:
        raise DatoInvalido("La contraseña repite demasiado los mismos caracteres.")
    if nombre and clave.strip().lower() == nombre.strip().lower():
        raise DatoInvalido("La contraseña no puede ser el nombre del usuario.")


def huella(clave: str) -> str:
    sal = secrets.token_bytes(16)
    derivada = hashlib.scrypt(clave.encode("utf-8"), salt=sal, n=_N, r=_R, p=_P, dklen=_LARGO)
    return "$".join(["scrypt", str(_N), str(_R), str(_P), _b64(sal), _b64(derivada)])


def comprobar(clave: str, guardada: str | None) -> bool:
    """Compara en tiempo constante. Una huella vacía o dañada nunca deja entrar."""
    if not guardada:
        return False
    try:
        algoritmo, n, r, p, sal, derivada = guardada.split("$")
        if algoritmo != "scrypt":
            return False
        esperada = base64.b64decode(derivada)
        calculada = hashlib.scrypt(
            clave.encode("utf-8"),
            salt=base64.b64decode(sal),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(esperada),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calculada, esperada)


def temporal() -> str:
    """Contraseña temporal legible (sin 0/O ni 1/l) para entregar en persona."""
    cuerpo = "".join(secrets.choice(_ALFABETO_TEMPORAL) for _ in range(12))
    return f"{cuerpo[:4]}-{cuerpo[4:8]}-{cuerpo[8:]}"


def _b64(datos: bytes) -> str:
    return base64.b64encode(datos).decode("ascii")
