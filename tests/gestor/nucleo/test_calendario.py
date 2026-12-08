"""Calendario del gestor: una capa sobre el calendario único de la aplicación (ADR-010)."""

from datetime import date, timedelta

import pytest

from app.engine.temporal.calendar import CalendarUtils, UnidadPlazo
from app.gestor.nucleo.calendario import AVISO_TUTELA, CalendarioJudicial, PerfilCalendario
from app.gestor.nucleo.errores import ReglaIncumplida

CAL = CalendarioJudicial()
PERFILES_QUE_CALCULAN = (
    PerfilCalendario.JUDICIAL_ORDINARIO,
    PerfilCalendario.ADMINISTRATIVO,
    PerfilCalendario.MERCANTIL_CONVENCIONAL,
    PerfilCalendario.HABEAS_CORPUS,
)


@pytest.mark.parametrize("perfil", PERFILES_QUE_CALCULAN)
def test_da_lo_mismo_que_el_calendario_de_la_aplicacion(perfil):
    inicio = date(2026, 1, 2)
    while inicio < date(2027, 1, 31):
        for dias in (1, 3, 10, 30):
            esperado = CalendarUtils.calcular_vencimiento(
                inicio, dias, UnidadPlazo.DIAS_HABILES, perfil
            )
            assert CAL.sumar_dias(inicio, dias, perfil).fecha == esperado.fecha
        assert (
            CAL.sumar_meses(inicio, 2, perfil).fecha
            == CalendarUtils.calcular_vencimiento(inicio, 2, UnidadPlazo.MESES, perfil).fecha
        )
        inicio += timedelta(days=11)


def test_traza_explica_los_dias_saltados():
    # Viernes 18/12/2026 + 1 día hábil: la vacancia judicial lleva el término a enero.
    vence = CAL.sumar_dias(date(2026, 12, 18), 1)
    assert vence.fecha == date(2027, 1, 12)
    assert any("vacancia" in motivo.lower() for _, motivo in vence.traza)
    assert vence.perfil is PerfilCalendario.JUDICIAL_ORDINARIO


def test_plazos_de_tutela_bloqueados_hasta_la_respuesta_del_despacho():
    for sumar in (CAL.sumar_dias, CAL.sumar_meses, CAL.sumar_anios):
        with pytest.raises(ReglaIncumplida, match="tutela"):
            sumar(date(2026, 12, 4), 3, PerfilCalendario.TUTELA)
    assert "Preguntas al despacho" in AVISO_TUTELA


def test_siguiente_habil_y_dias_habiles_entre():
    assert CAL.siguiente_habil(date(2026, 12, 5)) == date(2026, 12, 7)  # sábado -> lunes
    assert CAL.siguiente_habil(date(2026, 12, 7)) == date(2026, 12, 7)
    assert CAL.dias_habiles_entre(date(2026, 11, 30), date(2026, 12, 4)) == 4
    assert CAL.dias_habiles_entre(date(2026, 12, 4), date(2026, 11, 30)) == -4
    assert CAL.es_habil(date(2026, 12, 25)) is False
