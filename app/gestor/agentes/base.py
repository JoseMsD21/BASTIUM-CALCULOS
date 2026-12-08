"""Tipos comunes del orquestador de IA."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Protocol

from app.gestor.nucleo.errores import ServicioNoDisponible


class Nivel(IntEnum):
    """Complejidad de una tarea. DETERMINISTA no llama a ningún modelo."""

    DETERMINISTA = 0
    BAJO = 1
    MEDIO = 2
    ALTO = 3


@dataclass(frozen=True)
class Solicitud:
    sistema: str
    usuario: str
    temperatura: float = 0.0
    max_tokens: int = 1024
    json: bool = False


@dataclass(frozen=True)
class Respuesta:
    texto: str
    proveedor: str
    modelo: str
    tokens_entrada: int = 0
    tokens_salida: int = 0
    desde_cache: bool = False
    meta: dict[str, str] = field(default_factory=dict)


class ErrorProveedor(ServicioNoDisponible):
    """Un proveedor falló (red, cuota, llave inválida). El enrutador prueba el siguiente."""


class Proveedor(Protocol):
    nombre: str
    es_local: bool

    def generar(self, modelo: str, solicitud: Solicitud) -> Respuesta: ...
