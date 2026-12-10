"""Estrategias de liquidación por área.

El código está partido por área (2026-12-08): `comun.py` tiene las piezas compartidas y la clase
base; cada área tiene su archivo. Este paquete reexporta los nombres de siempre, así que
`from app.services.area_strategy import ...` sigue funcionando igual.
"""

from app.services.area_strategy.civil_familia import CivilFamiliaStrategy  # noqa: F401
from app.services.area_strategy.comercial import ComercialStrategy  # noqa: F401
from app.services.area_strategy.comun import (  # noqa: F401
    CATEGORIA_FRUTO_CIVIL,
    CATEGORIA_INDEMNIZACION_PERJUICIOS,
    CATEGORIA_SALARIOS_DEJADOS_DE_PERCIBIR,
    AreaStrategy,
    _estrategia_imputacion_por_obligacion,
    _evento_costas_procesales,
    _fusionar_resultados,
    _liquidar_por_obligacion,
)
from app.services.area_strategy.honorarios import HonorariosStrategy  # noqa: F401
from app.services.area_strategy.laboral import LaboralStrategy  # noqa: F401
from app.services.area_strategy.sancionatorio import SancionatorioStrategy  # noqa: F401
from app.services.area_strategy.tributario import TributarioStrategy  # noqa: F401
