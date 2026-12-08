"""Errores de dominio con mensaje en español y salida RFC 9457 (Problem Details)."""

from __future__ import annotations

from typing import Any


class BastiumError(Exception):
    """Error base. `mensaje` lo lee el abogado; `detalle` ayuda a soporte."""

    codigo = "error"
    estado_http = 500

    def __init__(self, mensaje: str, *, detalle: dict[str, Any] | None = None) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.detalle = detalle or {}

    def a_problema(self) -> dict[str, Any]:
        """Representación RFC 9457 para respuestas de la API."""
        return {
            "type": f"urn:bastium:error:{self.codigo}",
            "title": self.mensaje,
            "status": self.estado_http,
            **({"detalle": self.detalle} if self.detalle else {}),
        }


class DatoInvalido(BastiumError):
    codigo = "dato-invalido"
    estado_http = 422


class NoEncontrado(BastiumError):
    codigo = "no-encontrado"
    estado_http = 404


class ReglaIncumplida(BastiumError):
    """Una regla jurídica o de negocio impide continuar (p. ej. requisito crítico)."""

    codigo = "regla-incumplida"
    estado_http = 409


class ServicioNoDisponible(BastiumError):
    """Un servicio externo (IA, portal judicial, correo) no respondió."""

    codigo = "servicio-no-disponible"
    estado_http = 503


class ModuloNoLicenciado(BastiumError):
    codigo = "modulo-no-licenciado"
    estado_http = 403
