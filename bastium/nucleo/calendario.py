"""Calendario judicial colombiano propio (Sprint 131, bloque D), sin la librería `holidays`.

Fuentes de cada regla (respuestas del despacho del 27/11/2026 y del 30/11/2026):
- Festivos: Ley 51 de 1983 (Ley Emiliani: traslado al lunes siguiente) y fiestas móviles
  calculadas desde el domingo de Pascua (algoritmo de Meeus/Jones/Butcher).
- Nuestra Señora del Rosario de Chiquinquirá: Ley 2578 de 2026, art. 6 (9 de julio,
  trasladable). Texto aún no verificado en el Diario Oficial: mientras tanto el vencimiento
  se calcula con y sin ese festivo y se usa la fecha MÁS TEMPRANA (Sprint 131, P3).
- Vacancia judicial colectiva: 20 de diciembre a 10 de enero, ambos incluidos (Ley 31 de
  1971, art. 1; Decreto 1660 de 1978, arts. 107 y 108).
- Semana Santa: lunes, martes y miércoles santos sin despacho (C-063 de 1996); jueves y
  viernes santos son festivos.
- Plazos de meses o años: de fecha a fecha (Ley 4 de 1913, art. 59); si el último día no es
  hábil, vence el siguiente hábil (art. 62; C.Co., art. 829).
- Notificación por mensaje de datos: se entiende surtida al terminar los dos días hábiles
  siguientes al envío, y los términos corren desde el día siguiente (Ley 2213 de 2022,
  art. 8); con la condición de la C-420 de 2020, se cuenta desde el acuse o la constancia
  de acceso cuando es posterior.

Los perfiles son datos (`PERFILES`): agregar uno no exige cambiar el algoritmo.
"""

from __future__ import annotations

import calendar as _cal
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import StrEnum
from functools import lru_cache


class PerfilCalendario(StrEnum):
    JUDICIAL_ORDINARIO = "JUDICIAL_ORDINARIO"
    TUTELA = "TUTELA"
    HABEAS_CORPUS = "HABEAS_CORPUS"
    ADMINISTRATIVO = "ADMINISTRATIVO"
    PENAL = "PENAL"
    MERCANTIL_CONVENCIONAL = "MERCANTIL_CONVENCIONAL"


@dataclass(frozen=True)
class ReglasPerfil:
    """Qué días descuenta un perfil. `dias_corridos=True`: cuenta todos los días."""

    descripcion: str
    dias_corridos: bool = False
    excluye_festivos: bool = True
    excluye_vacancia_fin_de_anio: bool = True
    excluye_semana_santa: bool = True
    cierre_en_habil: bool = True
    advertencia: str = ""


PERFILES: dict[PerfilCalendario, ReglasPerfil] = {
    PerfilCalendario.JUDICIAL_ORDINARIO: ReglasPerfil(
        "Términos judiciales en días hábiles (CGP art. 118; vacancias colectivas)."
    ),
    PerfilCalendario.TUTELA: ReglasPerfil(
        "Tutela: días hábiles sin suspensión por vacancia (Decreto 2591 de 1991).",
        excluye_vacancia_fin_de_anio=False,
        excluye_semana_santa=False,
        advertencia=(
            "Algunos acuerdos seccionales indican que en Semana Santa no se tramitan "
            "tutelas: confirme con el despacho judicial."
        ),
    ),
    PerfilCalendario.HABEAS_CORPUS: ReglasPerfil(
        "Hábeas corpus: días corridos, sin excepciones (Ley 1095 de 2006).",
        dias_corridos=True,
        excluye_festivos=False,
        excluye_vacancia_fin_de_anio=False,
        excluye_semana_santa=False,
        cierre_en_habil=False,
    ),
    PerfilCalendario.ADMINISTRATIVO: ReglasPerfil(
        "Actuaciones ante la administración: días hábiles sin vacancia judicial (CPACA).",
        excluye_vacancia_fin_de_anio=False,
        excluye_semana_santa=False,
    ),
    PerfilCalendario.PENAL: ReglasPerfil(
        "Penal: días hábiles con vacancias (Ley 906 de 2004).",
        advertencia="Perfil penal pendiente de confirmación del despacho.",
    ),
    PerfilCalendario.MERCANTIL_CONVENCIONAL: ReglasPerfil(
        "Plazo convencional mercantil: días comunes; si vence en inhábil, pasa al hábil "
        "(C.Co. art. 829).",
        dias_corridos=True,
    ),
}


@dataclass(frozen=True)
class Festivo:
    fecha: date
    nombre: str
    verificado: bool = True


def domingo_de_pascua(anio: int) -> date:
    """Algoritmo anónimo gregoriano (Meeus/Jones/Butcher)."""
    a = anio % 19
    b, c = divmod(anio, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    mes, dia = divmod(h + m - 7 * n + 114, 31)
    return date(anio, mes, dia + 1)


def _lunes_siguiente(fecha: date) -> date:
    """Ley Emiliani: si no cae en lunes, se traslada al lunes siguiente."""
    return fecha + timedelta(days=(7 - fecha.weekday()) % 7)


# Festivo de Chiquinquirá: Ley 2578 de 2026, art. 6 (vigente desde 2026).
ANIO_INICIO_CHIQUINQUIRA = 2026


@lru_cache(maxsize=256)
def festivos(anio: int) -> tuple[Festivo, ...]:
    """Festivos nacionales del año, ordenados por fecha."""
    pascua = domingo_de_pascua(anio)
    lista = [
        Festivo(date(anio, 1, 1), "Año Nuevo"),
        Festivo(_lunes_siguiente(date(anio, 1, 6)), "Reyes Magos"),
        Festivo(_lunes_siguiente(date(anio, 3, 19)), "San José"),
        Festivo(pascua - timedelta(days=3), "Jueves Santo"),
        Festivo(pascua - timedelta(days=2), "Viernes Santo"),
        Festivo(date(anio, 5, 1), "Día del Trabajo"),
        Festivo(pascua + timedelta(days=43), "Ascensión del Señor"),
        Festivo(pascua + timedelta(days=64), "Corpus Christi"),
        Festivo(pascua + timedelta(days=71), "Sagrado Corazón"),
        Festivo(_lunes_siguiente(date(anio, 6, 29)), "San Pedro y San Pablo"),
        Festivo(date(anio, 7, 20), "Independencia"),
        Festivo(date(anio, 8, 7), "Batalla de Boyacá"),
        Festivo(_lunes_siguiente(date(anio, 8, 15)), "Asunción de la Virgen"),
        Festivo(_lunes_siguiente(date(anio, 10, 12)), "Día de la Raza"),
        Festivo(_lunes_siguiente(date(anio, 11, 1)), "Todos los Santos"),
        Festivo(_lunes_siguiente(date(anio, 11, 11)), "Independencia de Cartagena"),
        Festivo(date(anio, 12, 8), "Inmaculada Concepción"),
        Festivo(date(anio, 12, 25), "Navidad"),
    ]
    if anio >= ANIO_INICIO_CHIQUINQUIRA:
        lista.append(
            Festivo(
                _lunes_siguiente(date(anio, 7, 9)),
                "Virgen del Rosario de Chiquinquirá (Ley 2578 de 2026, por verificar)",
                verificado=False,
            )
        )
    return tuple(sorted(lista, key=lambda f: f.fecha))


@dataclass
class Traza:
    """Por qué un día no contó. Se imprime en el documento para que el juez lo revise."""

    saltados: list[tuple[date, str]] = field(default_factory=list)
    alertas: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Vencimiento:
    fecha: date
    perfil: PerfilCalendario
    traza: tuple[tuple[date, str], ...]
    alertas: tuple[str, ...]
    fecha_sin_festivos_por_verificar: date | None = None


class CalendarioJudicial:
    """Cómputo de plazos. Inmutable y sin estado: seguro entre hilos."""

    def motivo_inhabil(
        self,
        fecha: date,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
        *,
        incluir_por_verificar: bool = True,
    ) -> str | None:
        """Motivo por el que `fecha` no es hábil en el perfil, o None si es hábil."""
        reglas = PERFILES[perfil]
        if reglas.dias_corridos:
            return None
        if fecha.weekday() == 5:
            return "sábado"
        if fecha.weekday() == 6:
            return "domingo"
        if reglas.excluye_festivos:
            for festivo in festivos(fecha.year):
                if festivo.fecha == fecha and (festivo.verificado or incluir_por_verificar):
                    return f"festivo: {festivo.nombre}"
        if reglas.excluye_vacancia_fin_de_anio and (
            (fecha.month == 12 and fecha.day >= 20) or (fecha.month == 1 and fecha.day <= 10)
        ):
            return "vacancia judicial (20 de diciembre a 10 de enero)"
        if reglas.excluye_semana_santa:
            jueves = domingo_de_pascua(fecha.year) - timedelta(days=3)
            if jueves - timedelta(days=3) <= fecha < jueves:
                return "vacancia de Semana Santa"
        return None

    def es_habil(
        self,
        fecha: date,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
        *,
        incluir_por_verificar: bool = True,
    ) -> bool:
        return (
            self.motivo_inhabil(fecha, perfil, incluir_por_verificar=incluir_por_verificar)
            is None
        )

    def _es_habil_comun(self, fecha: date, incluir_por_verificar: bool) -> bool:
        """Día hábil para el cierre de plazos de meses o días corridos (sin vacancias)."""
        if fecha.weekday() >= 5:
            return False
        return not any(
            f.fecha == fecha and (f.verificado or incluir_por_verificar)
            for f in festivos(fecha.year)
        )

    def siguiente_habil(
        self,
        fecha: date,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
        *,
        incluir_por_verificar: bool = True,
        traza: Traza | None = None,
    ) -> date:
        """`fecha` si es hábil; si no, el siguiente día hábil del perfil."""
        reglas = PERFILES[perfil]
        while True:
            if reglas.dias_corridos:
                if not reglas.cierre_en_habil or self._es_habil_comun(
                    fecha, incluir_por_verificar
                ):
                    return fecha
                motivo = "cierre en día inhábil: pasa al siguiente hábil (C.Co. art. 829)"
            else:
                motivo = self.motivo_inhabil(
                    fecha, perfil, incluir_por_verificar=incluir_por_verificar
                )
                if motivo is None:
                    return fecha
            if traza is not None:
                traza.saltados.append((fecha, motivo))
            fecha += timedelta(days=1)

    def _sumar_dias(
        self, inicio: date, dias: int, perfil: PerfilCalendario, incluir: bool, traza: Traza
    ) -> date:
        if dias < 0:
            raise ValueError("El número de días no puede ser negativo")
        reglas = PERFILES[perfil]
        fecha, contados = inicio, 0
        while contados < dias:
            fecha += timedelta(days=1)
            if reglas.dias_corridos:
                contados += 1
                continue
            motivo = self.motivo_inhabil(fecha, perfil, incluir_por_verificar=incluir)
            if motivo is None:
                contados += 1
            else:
                traza.saltados.append((fecha, motivo))
        if reglas.dias_corridos and reglas.cierre_en_habil:
            fecha = self.siguiente_habil(fecha, perfil, incluir_por_verificar=incluir, traza=traza)
        return fecha

    def sumar_dias(
        self,
        inicio: date,
        dias: int,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> Vencimiento:
        """Vence el día `dias` contado desde el día SIGUIENTE a `inicio` (CGP art. 118).

        Si en el recorrido hay un festivo por verificar, se calcula también sin él y se
        devuelve la fecha más temprana, con alerta (Sprint 131, P3).
        """
        traza = Traza()
        con = self._sumar_dias(inicio, dias, perfil, True, traza)
        sin = self._sumar_dias(inicio, dias, perfil, False, Traza())
        return self._resultado(con, sin, perfil, traza)

    def sumar_meses(
        self,
        inicio: date,
        meses: int,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> Vencimiento:
        """Plazo de meses de fecha a fecha (Ley 4 de 1913, art. 59); cierre en hábil (art. 62).

        Si el mes de llegada no tiene ese día (31 de febrero), vence el último día del mes.
        """
        if meses < 1:
            raise ValueError("El plazo debe ser de al menos un mes")
        total = inicio.month - 1 + meses
        anio, mes = inicio.year + total // 12, total % 12 + 1
        dia = min(inicio.day, _cal.monthrange(anio, mes)[1])
        nominal = date(anio, mes, dia)
        traza = Traza()
        if nominal.day != inicio.day:
            traza.alertas.append(
                f"El mes de llegada no tiene día {inicio.day}: se toma el último día del mes."
            )
        con = self.siguiente_habil(nominal, perfil, incluir_por_verificar=True, traza=traza)
        sin = self.siguiente_habil(nominal, perfil, incluir_por_verificar=False)
        return self._resultado(con, sin, perfil, traza)

    def sumar_anios(
        self,
        inicio: date,
        anios: int,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> Vencimiento:
        return self.sumar_meses(inicio, anios * 12, perfil)

    def _resultado(
        self, con: date, sin: date, perfil: PerfilCalendario, traza: Traza
    ) -> Vencimiento:
        alertas = list(traza.alertas)
        if PERFILES[perfil].advertencia:
            alertas.append(PERFILES[perfil].advertencia)
        fecha = min(con, sin)
        if con != sin:
            alertas.append(
                "Festivo pendiente de verificación en el Diario Oficial: vencimiento "
                "calculado con la fecha más temprana."
            )
        return Vencimiento(
            fecha=fecha,
            perfil=perfil,
            traza=tuple(traza.saltados),
            alertas=tuple(alertas),
            fecha_sin_festivos_por_verificar=sin if con != sin else None,
        )

    def dias_habiles_entre(
        self,
        desde: date,
        hasta: date,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> int:
        """Días hábiles en (desde, hasta]: el primero no cuenta, el último sí."""
        if hasta < desde:
            return -self.dias_habiles_entre(hasta, desde, perfil)
        total, fecha = 0, desde
        while fecha < hasta:
            fecha += timedelta(days=1)
            if self.es_habil(fecha, perfil, incluir_por_verificar=False):
                total += 1
        return total

    def notificacion_mensaje_datos(
        self,
        fecha_envio: date,
        fecha_acuse: date | None = None,
        perfil: PerfilCalendario = PerfilCalendario.JUDICIAL_ORDINARIO,
    ) -> tuple[date, date, tuple[str, ...]]:
        """(fecha en que se entiende surtida, primer día del término, alertas).

        Ley 2213 de 2022, art. 8: surtida al terminar los dos días hábiles siguientes al
        envío; el término empieza a correr al día siguiente. C-420 de 2020: si el acuse o la
        constancia de acceso es posterior, se cuenta desde ese momento.
        """
        surtida = self.sumar_dias(fecha_envio, 2, perfil).fecha
        alertas: list[str] = []
        if fecha_acuse is None:
            alertas.append(
                "Sin constancia de acuse o acceso: el término podría computarse desde una "
                "fecha posterior (C-420 de 2020)."
            )
        elif fecha_acuse > surtida:
            surtida = self.siguiente_habil(fecha_acuse, perfil)
        inicio = self.sumar_dias(surtida, 1, perfil).fecha
        return surtida, inicio, tuple(alertas)
