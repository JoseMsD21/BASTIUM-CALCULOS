import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from functools import cache

import holidays


class PerfilCalendario(StrEnum):
    """Perfil de calendario de una actuación (respuesta del despacho del 27/11/2026,
    Sprint 118 P6, docs/despacho/Preguntas-Para-Abogado-Respondidas.md). PENAL existe en la lista,
    pero no calcula: el despacho pide elegir el perfil por despacho, sin cálculo automático."""

    JUDICIAL_ORDINARIO = "JUDICIAL_ORDINARIO"
    TUTELA = "TUTELA"
    HABEAS_CORPUS = "HABEAS_CORPUS"
    ADMINISTRATIVO = "ADMINISTRATIVO"
    MERCANTIL_CONVENCIONAL = "MERCANTIL_CONVENCIONAL"
    PENAL = "PENAL"


class PerfilPorDespachoError(ValueError):
    """El perfil no se calcula solo: hay que elegir el perfil real del despacho."""


@dataclass(frozen=True)
class ReglasPerfil:
    """Qué días excluye un perfil: cada perfil es una fila de datos, no código."""

    excluye_fines_de_semana: bool
    excluye_festivos: bool
    aplica_vacancia_fin_de_anio: bool
    aplica_semana_santa: bool
    norma: str
    # Plazos convencionales: los días del término se cuentan todos (días comunes); las
    # exclusiones de arriba solo deciden si el día de cierre es hábil.
    cuenta_dias_comunes: bool = False
    # Algunos despachos están exceptuados de la vacancia: no se calcula sin elegir el perfil.
    requiere_perfil_por_despacho: bool = False


REGLAS_POR_PERFIL: dict[PerfilCalendario, ReglasPerfil] = {
    PerfilCalendario.JUDICIAL_ORDINARIO: ReglasPerfil(
        True, True, True, True, "Ley 31/1971 art. 1 lit. a y b; Decreto 1660/1978 arts. 107-108"
    ),
    PerfilCalendario.TUTELA: ReglasPerfil(
        False, False, False, False, "Decreto 2591/1991 art. 1: todos los días y horas son hábiles"
    ),
    PerfilCalendario.HABEAS_CORPUS: ReglasPerfil(
        False, False, False, False, "Decreto 2591/1991 art. 1: todos los días y horas son hábiles"
    ),
    PerfilCalendario.ADMINISTRATIVO: ReglasPerfil(
        True, True, False, False, "La vacancia judicial es régimen de la Rama Judicial"
    ),
    PerfilCalendario.MERCANTIL_CONVENCIONAL: ReglasPerfil(
        True,
        True,
        False,
        False,
        "Ley 4/1913 art. 62; C.Co. art. 829: plazo convencional en días comunes, cierre en hábil",
        cuenta_dias_comunes=True,
    ),
    PerfilCalendario.PENAL: ReglasPerfil(
        True,
        True,
        True,
        True,
        "Ley 31/1971 art. 1; Ley 270/1996: algunos despachos penales y de menores están "
        "exceptuados de la vacancia",
        requiere_perfil_por_despacho=True,
    ),
}


def _reglas_de(perfil: PerfilCalendario) -> ReglasPerfil:
    reglas = REGLAS_POR_PERFIL[perfil]
    if reglas.requiere_perfil_por_despacho:
        raise PerfilPorDespachoError(
            f"El perfil {perfil.value} no se calcula automáticamente: elija el perfil por "
            "despacho "
            "(algunos despachos penales y de menores están exceptuados de la vacancia; "
            "Ley 31/1971 art. 1)."
        )
    return reglas


class UnidadPlazo(StrEnum):
    DIAS_HABILES = "DIAS_HABILES"
    DIAS_CALENDARIO = "DIAS_CALENDARIO"
    MESES = "MESES"
    ANIOS = "ANIOS"


@dataclass(frozen=True)
class DiaSaltado:
    fecha: date
    motivo: str


@dataclass(frozen=True)
class Vencimiento:
    """Fecha de vencimiento y trazabilidad: cada día inhábil que se saltó, con su motivo."""

    fecha: date
    saltos: tuple[DiaSaltado, ...]


class CalendarUtils:
    """
    Motor de resolución de anomalías temporales.
    Garantiza que el software nunca colapse por inconsistencias
    en el calendario gregoriano (años bisiestos, meses de 30/31 días)
    y provee el cómputo de días hábiles judiciales colombianos.
    """

    @staticmethod
    def safe_create_date(year: int, month: int, desired_day: int) -> date:
        # Extrae el último día real del mes en ese año específico
        _, last_real_day = calendar.monthrange(year, month)

        # Si el día deseado (ej. 31) excede el día real (ej. 28), se topa al día real.
        actual_day = min(desired_day, last_real_day)

        return date(year, month, actual_day)

    @staticmethod
    @cache
    def _festivos_colombia(anio: int) -> frozenset:
        return frozenset(holidays.CO(years=anio).keys())

    @staticmethod
    @cache
    def _jueves_santo(anio: int) -> date:
        for fecha, nombre in holidays.CO(years=anio).items():
            if "Jueves Santo" in nombre:
                return fecha
        raise ValueError(
            f"La libreria 'holidays' no trajo 'Jueves Santo' para el año {anio} -- no se puede "
            "derivar la vacancia de Semana Santa sin esa fecha ancla."
        )

    @staticmethod
    @cache
    def _vacancia_semana_santa(anio: int) -> frozenset:
        # Lunes, Martes y Miercoles Santo (Jueves y Viernes Santo ya son festivos
        # oficiales, cubiertos por _festivos_colombia). Respuesta del despacho,
        # docs/despacho/Preguntas-Para-Abogado-Respondidas.md Sprint 6: excluir los tres dias
        # adicionales.
        jueves_santo = CalendarUtils._jueves_santo(anio)
        return frozenset(
            jueves_santo - timedelta(days=dias) for dias in (1, 2, 3)
        )

    @staticmethod
    def _en_vacancia_judicial_fin_de_anio(fecha: date) -> bool:
        # Ley 31 de 1971, art. 1 lit. b: del 20 de diciembre al 10 de enero de cada año,
        # inclusive. Respuesta del despacho del 27/11/2026 (Sprint 118 P1), que corrige la del
        # Sprint 6 ("11 de enero"). El 11 de enero es hábil salvo fin de semana/festivo.
        return (fecha.month == 12 and fecha.day >= 20) or (fecha.month == 1 and fecha.day <= 10)

    @staticmethod
    def es_dia_habil(
        fecha: date, perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO
    ) -> bool:
        reglas = _reglas_de(perfil)
        if reglas.excluye_fines_de_semana and fecha.weekday() >= 5:  # 5=sábado, 6=domingo
            return False
        if reglas.excluye_festivos and fecha in CalendarUtils._festivos_colombia(fecha.year):
            return False
        if reglas.aplica_vacancia_fin_de_anio and CalendarUtils._en_vacancia_judicial_fin_de_anio(
            fecha
        ):
            return False
        return not (
            reglas.aplica_semana_santa
            and fecha in CalendarUtils._vacancia_semana_santa(fecha.year)
        )

    @staticmethod
    def _motivo_inhabil(fecha: date, perfil: PerfilCalendario) -> str:
        reglas = _reglas_de(perfil)
        if reglas.excluye_fines_de_semana and fecha.weekday() >= 5:
            return "fin de semana"
        if reglas.excluye_festivos and fecha in CalendarUtils._festivos_colombia(fecha.year):
            return "festivo"
        if reglas.aplica_vacancia_fin_de_anio and CalendarUtils._en_vacancia_judicial_fin_de_anio(
            fecha
        ):
            return "vacancia judicial (20/12 a 10/01)"
        return "vacancia de Semana Santa"

    @staticmethod
    def calcular_vencimiento(
        fecha_inicio: date,
        cantidad: int,
        unidad: UnidadPlazo,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> Vencimiento:
        """Vencimiento de un término con la lista de días saltados y su motivo (respuesta del
        despacho del 27/11/2026, Sprint 79 P2). Días hábiles: solo cuentan los hábiles del
        perfil (salvo perfiles de días comunes). Días calendario, meses y años se cuentan por
        calendario y, si el último día es inhábil, pasan al primer hábil."""
        if cantidad < 1:
            raise ValueError("cantidad debe ser al menos 1")
        reglas = _reglas_de(perfil)
        saltos: list[DiaSaltado] = []

        if unidad is UnidadPlazo.DIAS_HABILES and not reglas.cuenta_dias_comunes:
            fecha = fecha_inicio
            contados = 0
            while contados < cantidad:
                fecha += timedelta(days=1)
                if CalendarUtils.es_dia_habil(fecha, perfil):
                    contados += 1
                else:
                    saltos.append(DiaSaltado(fecha, CalendarUtils._motivo_inhabil(fecha, perfil)))
            return Vencimiento(fecha, tuple(saltos))

        if unidad in (UnidadPlazo.DIAS_HABILES, UnidadPlazo.DIAS_CALENDARIO):
            fecha = fecha_inicio + timedelta(days=cantidad)
        else:
            meses = cantidad * (12 if unidad is UnidadPlazo.ANIOS else 1)
            total = fecha_inicio.month - 1 + meses
            fecha = CalendarUtils.safe_create_date(
                fecha_inicio.year + total // 12, total % 12 + 1, fecha_inicio.day
            )
        while not CalendarUtils.es_dia_habil(fecha, perfil):
            saltos.append(DiaSaltado(fecha, CalendarUtils._motivo_inhabil(fecha, perfil)))
            fecha += timedelta(days=1)
        return Vencimiento(fecha, tuple(saltos))

    @staticmethod
    def sumar_dias_habiles(
        fecha_inicio: date,
        n: int,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> date:
        if n < 0:
            raise ValueError("sumar_dias_habiles no admite n negativo")

        fecha = fecha_inicio
        dias_contados = 0
        while dias_contados < n:
            fecha += timedelta(days=1)
            if CalendarUtils.es_dia_habil(fecha, perfil):
                dias_contados += 1
        return fecha

    @staticmethod
    def dias_habiles_entre(
        fecha_inicio: date,
        fecha_fin: date,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> int:
        if fecha_fin < fecha_inicio:
            raise ValueError("fecha_fin no puede ser anterior a fecha_inicio")

        fecha = fecha_inicio
        dias = 0
        while fecha < fecha_fin:
            fecha += timedelta(days=1)
            if CalendarUtils.es_dia_habil(fecha, perfil):
                dias += 1
        return dias

    @staticmethod
    def notificacion_surtida_el(fecha_envio: date) -> date:
        # Regla pág. 4 del PDF: la notificación digital se entiende surtida
        # 2 días hábiles después del envío.
        return CalendarUtils.sumar_dias_habiles(fecha_envio, 2)

    @staticmethod
    def vencimiento_calendario(
        fecha_inicio: date,
        meses: int,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> date:
        if meses < 1:
            raise ValueError("meses debe ser al menos 1")

        total_meses = fecha_inicio.month - 1 + meses
        anio_destino = fecha_inicio.year + total_meses // 12
        mes_destino = total_meses % 12 + 1

        fecha_objetivo = CalendarUtils.safe_create_date(
            anio_destino, mes_destino, fecha_inicio.day
        )

        while not CalendarUtils.es_dia_habil(fecha_objetivo, perfil):
            fecha_objetivo += timedelta(days=1)

        return fecha_objetivo

    @staticmethod
    def dias_comerciales_360(fecha_inicio: date, fecha_fin: date) -> int:
        """Cuenta días trabajados/transcurridos bajo la convención "comercial"
        colombiana de año de 360 días (12 meses de 30 días), conteo inclusivo
        (el primer día cuenta) -- confirmado por el despacho para prestaciones
        sociales (cesantías/prima), Sprint 30/Sprint 3:
        `docs/despacho/Preguntas-Para-Abogado-Respondidas.md`, "Dias_Trabajados =
        (Fecha_Fin - Fecha_Inicio) + 1... bajo la premisa de meses de 30
        días". El día 31 de cualquier mes se topa a "día 30" (no existe en un
        mes comercial de 30 días); los meses de 28/29 días (febrero) NO se
        topan hacia arriba, cuentan sus días reales -- no es "todo mes vale
        30", es la posición del día dentro del mes la que se topa hacia
        abajo. NO usar para densidad de semanas pensional (Sentencia
        SL138-2024, Sprint 17): ese cómputo usa días calendario reales
        (365/366), sin esta ficción de 30 días -- son dos convenciones
        distintas por rubro, confirmadas explícitamente como no
        intercambiables."""
        if fecha_fin < fecha_inicio:
            raise ValueError("fecha_fin no puede ser anterior a fecha_inicio")

        dia_inicio = min(fecha_inicio.day, 30)
        dia_fin = min(fecha_fin.day, 30)
        dias = (
            (fecha_fin.year - fecha_inicio.year) * 360
            + (fecha_fin.month - fecha_inicio.month) * 30
            + (dia_fin - dia_inicio)
        )
        return dias + 1
