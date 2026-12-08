"""Calendario judicial del gestor: una capa delgada sobre el calendario único de la aplicación.

Una sola pieza por función (ADR-010): los festivos, la vacancia y las reglas de cada perfil salen
de `app.engine.temporal.calendar` (respuesta del despacho del 27/11/2026, Sprint 118 P6). Aquí solo
se adapta la forma que usan los módulos del gestor (sumar días, meses o años y contar días
hábiles hasta un vencimiento).

Plazos de tutela: el despacho distinguió interponer (todos los días son hábiles) de impugnar y
fallar (días hábiles sin vacancia, "verificar caso a caso"). Mientras responde la pregunta
abierta del Sprint 132, el gestor NO calcula plazos de tutela: los bloquea con un aviso.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from app.engine.temporal.calendar import CalendarUtils, PerfilCalendario, UnidadPlazo
from app.gestor.nucleo.errores import ReglaIncumplida

__all__ = ["CalendarioJudicial", "PerfilCalendario", "Vencimiento"]

AVISO_TUTELA = (
    "Plazo de tutela sin calcular: falta la respuesta del despacho sobre cómo se cuentan los "
    "días para impugnar y fallar (Preguntas al despacho, Sprint 132). Cuéntelo a mano."
)


@dataclass(frozen=True)
class Vencimiento:
    fecha: date
    perfil: PerfilCalendario
    traza: tuple[tuple[date, str], ...]
    alertas: tuple[str, ...]


class CalendarioJudicial:
    """Sumar plazos y contar días hábiles con las reglas del calendario único."""

    def _vencer(
        self, inicio: date, cantidad: int, unidad: UnidadPlazo, perfil: PerfilCalendario
    ) -> Vencimiento:
        if perfil is PerfilCalendario.TUTELA:
            raise ReglaIncumplida(AVISO_TUTELA)
        resultado = CalendarUtils.calcular_vencimiento(inicio, cantidad, unidad, perfil)
        traza = tuple((s.fecha, s.motivo) for s in resultado.saltos)
        return Vencimiento(resultado.fecha, perfil, traza, ())

    def sumar_dias(
        self,
        inicio: date,
        dias: int,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> Vencimiento:
        """Días del término según el perfil (hábiles, o comunes con cierre en hábil)."""
        return self._vencer(inicio, dias, UnidadPlazo.DIAS_HABILES, perfil)

    def sumar_meses(
        self,
        inicio: date,
        meses: int,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> Vencimiento:
        return self._vencer(inicio, meses, UnidadPlazo.MESES, perfil)

    def sumar_anios(
        self,
        inicio: date,
        anios: int,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> Vencimiento:
        return self._vencer(inicio, anios, UnidadPlazo.ANIOS, perfil)

    def es_habil(
        self, fecha: date, perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO
    ) -> bool:
        return CalendarUtils.es_dia_habil(fecha, perfil)

    def siguiente_habil(
        self, fecha: date, perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO
    ) -> date:
        """`fecha` si es hábil; si no, el primer día hábil siguiente."""
        while not CalendarUtils.es_dia_habil(fecha, perfil):
            fecha += timedelta(days=1)
        return fecha

    def dias_habiles_entre(
        self,
        desde: date,
        hasta: date,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> int:
        """Días hábiles en (desde, hasta]; negativo si `hasta` es anterior a `desde`."""
        if hasta < desde:
            return -CalendarUtils.dias_habiles_entre(hasta, desde, perfil)
        return CalendarUtils.dias_habiles_entre(desde, hasta, perfil)
