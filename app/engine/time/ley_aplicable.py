"""Ley procesal aplicable a un término según su fecha de inicio.

Art. 624 CGP (que reformó el art. 40 de la Ley 153 de 1887): los términos que ya empezaron a
correr siguen la ley vigente al comenzar. Nuevo Código Procesal del Trabajo (Ley 2452 de 2025,
art. 330): los procesos iniciados antes siguen las normas anteriores. Respuesta del despacho del
27/11/2026, Sprint 79 P3 (docs/despacho/Preguntas-Para-Abogado-Respondidas.md).
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

# La Rama Judicial anunció la vigencia el 6 de abril de 2026 (otras fuentes, 2 de abril):
# parámetro, a cotejar con el Diario Oficial.
FECHA_VIGENCIA_CPT = date(2026, 4, 6)

ALERTA_TERMINO_ANTERIOR_AL_CPT = (
    "Término iniciado antes de la vigencia del nuevo Código Procesal del Trabajo: "
    "se aplica la ley vigente al iniciar el término"
)


class LeyProcesalLaboral(StrEnum):
    CPT_ANTERIOR = "CPT_ANTERIOR"
    NUEVO_CPT = "NUEVO_CPT"


@dataclass(frozen=True)
class LeyAplicable:
    ley: LeyProcesalLaboral
    fecha_inicio_termino: date
    fecha_vigencia_cpt: date
    alerta: str | None


def ley_aplicable(
    fecha_inicio_termino: date, fecha_vigencia_cpt: date = FECHA_VIGENCIA_CPT
) -> LeyAplicable:
    """Ley procesal laboral que rige un término, fijada en la fecha en que empezó a correr."""
    if fecha_inicio_termino < fecha_vigencia_cpt:
        return LeyAplicable(
            LeyProcesalLaboral.CPT_ANTERIOR,
            fecha_inicio_termino,
            fecha_vigencia_cpt,
            ALERTA_TERMINO_ANTERIOR_AL_CPT,
        )
    return LeyAplicable(
        LeyProcesalLaboral.NUEVO_CPT, fecha_inicio_termino, fecha_vigencia_cpt, None
    )
