"""Reloj inyectable en hora de Colombia: las pruebas fijan la fecha, la aplicación usa la real."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Protocol

try:
    from zoneinfo import ZoneInfo

    ZONA_COLOMBIA = ZoneInfo("America/Bogota")
except Exception:  # pragma: no cover - Windows sin tzdata: Colombia no usa horario de verano
    ZONA_COLOMBIA = timezone(timedelta(hours=-5), "COT")


class Reloj(Protocol):
    def ahora(self) -> datetime: ...

    def hoy(self) -> date: ...


class RelojSistema:
    def ahora(self) -> datetime:
        return datetime.now(ZONA_COLOMBIA)

    def hoy(self) -> date:
        return self.ahora().date()


class RelojFijo:
    """Para pruebas y para reproducir un cálculo «a la fecha de» un día pasado."""

    def __init__(self, momento: datetime) -> None:
        if momento.tzinfo is None:
            momento = momento.replace(tzinfo=ZONA_COLOMBIA)
        self._momento = momento

    def ahora(self) -> datetime:
        return self._momento

    def hoy(self) -> date:
        return self._momento.date()

    def avanzar(self, **delta: int) -> None:
        self._momento += timedelta(**delta)
