"""Area(s) del derecho y unidad de medida por cada clave de
CATALOGO_PARAMETROS (Sprint 57). Centraliza en un solo lugar:

- La (de)serializacion JSON de `ParametroLegal.areas_derecho` (lista de
  codigos `AreaDerecho`), usada tanto por `parametro_service.agregar_valor()`
  como por `database/migraciones/migrate_parametros_area_unidad.py` como por
  `app/views/configuracion.py::ParametroFormDialog`, para no repetir
  `json.dumps`/`json.loads` en los tres lugares.
- `AREA_UNIDAD_POR_CLAVE`, el diccionario clave -> (areas, unidad) tal como
  se investigo leyendo el codigo real de que `AreaStrategy` usa cada clave y
  se reviso con el usuario -- ver
  docs/historico/superpowers/specs/2026-08-11-parametros-ux-dialogos-crud-design.md,
  seccion "Sprint 57 -> Tabla de area propuesta por clave". NO se vuelve a
  derivar aqui: se copia tal cual esa tabla ya aprobada. Import de un solo
  lugar (no de scripts/, que es un paquete de scripts ejecutables, no una
  libreria) para que tanto la migracion (Task 4) como la UI (Task 5) lo
  importen sin duplicarlo.

Las claves de prescripcion/caducidad no-ejecutiva (mas CIVIL_ANNUAL_RATE) que
estuvieron "sin wiring a produccion" quedaron conectadas en el Sprint 61 via
`opciones_tipo_accion_proceso_por_area()` (el combo "Tipo de accion/proceso"
de `ObligacionFormDialog`) y el fallback automatico de `CivilFamiliaStrategy`
para CIVIL_ANNUAL_RATE -- ver docs/historico/superpowers/specs/
2026-08-14-sprint61-wiring-parametros-prescripcion-design.md.
CADUCIDAD_ENRIQUECIMIENTO_SIN_CAUSA_MESES recibe deliberadamente 2 areas
(Civil/Familia y Comercial), por ser doctrina aplicable en las dos sin
evidencia de codigo que incline a una sola."""

from __future__ import annotations

import json
from datetime import date
from typing import TYPE_CHECKING

from database.models import AreaDerecho

if TYPE_CHECKING:
    from app.engine.temporal.prescripcion import TipoAccion

_CF = AreaDerecho.CIVIL_FAMILIA
_CO = AreaDerecho.COMERCIAL
_LA = AreaDerecho.LABORAL
_SA = AreaDerecho.SANCIONATORIO
_HO = AreaDerecho.HONORARIOS
_TR = AreaDerecho.TRIBUTARIO

_LAS_6_AREAS = [_CF, _CO, _LA, _SA, _HO, _TR]

# clave -> (areas_derecho, unidad). Ver docstring del modulo para la fuente.
AREA_UNIDAD_POR_CLAVE: dict[str, tuple[list[AreaDerecho], str]] = {
    # --- Grupo con area confirmada por codigo en ejecucion ---
    "USURA_MULTIPLICADOR": ([_CO], "veces"),
    "HONORARIOS_TOTAL_PCT": ([_HO], "%"),
    "ET635_PUNTOS_DESCUENTO": ([_TR], "puntos"),
    "PRESCRIPCION_EJECUTIVA_MESES": (_LAS_6_AREAS, "meses"),
    "SMLMV": ([_CF, _LA, _SA, _CO, _HO], "COP"),
    # Sprint 43: IPC_INDICE_ACUMULADO ahora tambien alimenta la indexacion IPC de
    # Honorarios (incondicional), Laboral/Sancionatorio (condicional) y Comercial
    # (modo b, pacto expreso) -- ver app/services/area_strategy/. Tributario ya
    # estaba en la lista (Art. 867-1 E.T., Sprint 15). Las 6 areas usan la clave
    # ahora, de ahi _LAS_6_AREAS en vez de enumerarlas a mano.
    "IPC_INDICE_ACUMULADO": (_LAS_6_AREAS, "índice"),
    "IBC_CONSUMO_ORDINARIO": ([_TR, _LA], "%"),
    "USURA_CONSUMO_ORDINARIO": ([_TR, _LA], "%"),
    "UVT": ([_TR, _SA], "COP"),
    # Sprint 96 (seguimiento): solo LaboralStrategy (trabajo domestico por dias).
    "AUXILIO_TRANSPORTE": ([_LA], "COP"),
    "EXTEMPORANEIDAD_PCT_MENSUAL": ([_TR], "%"),
    "INEXACTITUD_PCT": ([_TR], "%"),
    "INEXACTITUD_AGRAVADA_PCT": ([_TR], "%"),
    "ERROR_ARITMETICO_PCT": ([_TR], "%"),
    "SS_PENSION_PCT": ([_LA], "%"),
    "SS_SALUD_PCT": ([_LA], "%"),
    "SS_ARL_NIVEL_I_PCT": ([_LA], "%"),
    "SS_ARL_NIVEL_II_PCT": ([_LA], "%"),
    "SS_ARL_NIVEL_III_PCT": ([_LA], "%"),
    "SS_ARL_NIVEL_IV_PCT": ([_LA], "%"),
    "SS_ARL_NIVEL_V_PCT": ([_LA], "%"),
    "SS_FSP_TRAMO_1_PCT": ([_LA], "%"),
    "SS_FSP_TRAMO_2_PCT": ([_LA], "%"),
    "SS_FSP_TRAMO_3_PCT": ([_LA], "%"),
    "SS_FSP_TRAMO_4_PCT": ([_LA], "%"),
    "SS_FSP_TRAMO_5_PCT": ([_LA], "%"),
    "SS_FSP_TRAMO_6_PCT": ([_LA], "%"),
    # --- Grupo sin wiring a produccion todavia (Sprint 61) ---
    # Sprint 43: CIVIL_ANNUAL_RATE ahora tambien alimenta la tasa civil fija del
    # segundo termino de la formula de indexacion IPC de Honorarios y el modo (b)
    # de Comercial (capital indexado + interes civil puro) -- ver
    # AreaStrategy._tasa_civil_anual_pct en app/services/area_strategy/.
    "CIVIL_ANNUAL_RATE": ([_CF, _CO, _HO], "%"),
    "PRESCRIPCION_ORDINARIA_MESES": ([_CF], "meses"),
    "PRESCRIPCION_HONORARIOS_MESES": ([_HO], "meses"),
    "PRESCRIPCION_CAMBIARIA_DIRECTA_MESES": ([_CO], "meses"),
    "PRESCRIPCION_CAMBIARIA_REGRESO_TENEDOR_MESES": ([_CO], "meses"),
    "PRESCRIPCION_CAMBIARIA_REGRESO_ENTRE_OBLIGADOS_MESES": ([_CO], "meses"),
    "CADUCIDAD_IMPUGNACION_INEFICACIA_SOCIETARIA_MESES": ([_CO], "meses"),
    "CADUCIDAD_CHEQUES_MESES": ([_CO], "meses"),
    "CADUCIDAD_TRANSPORTE_MESES": ([_CO], "meses"),
    "CADUCIDAD_SEGURO_ORDINARIA_MESES": ([_CO], "meses"),
    "CADUCIDAD_SEGURO_EXTRAORDINARIA_MESES": ([_CO], "meses"),
    "CADUCIDAD_IMPUGNACION_ACTAS_SOCIALES_MESES": ([_CO], "meses"),
    "CADUCIDAD_ENRIQUECIMIENTO_SIN_CAUSA_MESES": ([_CF, _CO], "meses"),
    # Sprint 58: mismas areas que IPC_INDICE_ACUMULADO -- es el dato crudo del
    # que ese se deriva (ver CLAVE_CRUDA_DE en parametro_service.py). Actualizado
    # en el Sprint 43 junto con IPC_INDICE_ACUMULADO (ver arriba).
    "IPC_VARIACION_ANUAL": (_LAS_6_AREAS, "%"),
}


def serializar_areas(areas: list[AreaDerecho]) -> str:
    if not areas:
        raise ValueError("Debe seleccionarse al menos un area del derecho.")
    return json.dumps([area.value for area in areas])


def deserializar_areas(texto: str) -> list[AreaDerecho]:
    return [AreaDerecho(codigo) for codigo in json.loads(texto)]


# Hallazgo del despacho (01/12/2026): "el abogado aporta solo el tipo de proceso y el
# sistema sabe el término de prescripción que aplica". Las etiquetas nombran el PROCESO
# o el TÍTULO que el abogado reconoce; el término (años o meses) y su norma los muestra
# el sistema con `descripcion_termino`, nunca se le pregunta al abogado.
_ETIQUETA_CADUCIDAD: dict[str, str] = {
    "IMPUGNACION_INEFICACIA_SOCIETARIA": "Impugnación por ineficacia societaria",
    "CHEQUES": "Cheque",
    "ENRIQUECIMIENTO_SIN_CAUSA": "Enriquecimiento sin causa (título valor caducado)",
    "TRANSPORTE": "Contrato de transporte",
    "SEGURO_ORDINARIA": "Contrato de seguro (acción ordinaria)",
    "SEGURO_EXTRAORDINARIA": "Contrato de seguro (acción extraordinaria)",
    "IMPUGNACION_ACTAS_SOCIALES": "Impugnación de actas de asamblea o junta de socios",
}

# Norma que fija cada término. Solo las que el código ya cita o que son texto expreso
# de la ley; las demás muestran "plazo del catálogo del despacho".
_NORMA_TIPO_ACCION: dict[str, str] = {
    "ejecutiva": "Código Civil, art. 2536",
    "ordinaria": "Código Civil, art. 2536",
    "honorarios_profesionales": "Código Civil, art. 2542",
    "cambiaria_directa": "Código de Comercio, art. 789",
    "cambiaria_regreso_tenedor": "Código de Comercio, art. 790",
    "cambiaria_regreso_entre_obligados": "Código de Comercio, art. 791",
}
_NORMA_CADUCIDAD: dict[str, str] = {
    "CHEQUES": "Código de Comercio, art. 730",
    "ENRIQUECIMIENTO_SIN_CAUSA": "Código de Comercio, art. 882",
    "TRANSPORTE": "Código de Comercio, art. 993",
    "SEGURO_ORDINARIA": "Código de Comercio, art. 1081",
    "SEGURO_EXTRAORDINARIA": "Código de Comercio, art. 1081",
    "IMPUGNACION_ACTAS_SOCIALES": "Código de Comercio, art. 191",
}


def _etiqueta_tipo_accion(tipo_accion: TipoAccion) -> str:
    from app.engine.temporal.prescripcion import TipoAccion as _TipoAccion

    return {
        _TipoAccion.EJECUTIVA: "Proceso ejecutivo (cobro de una obligación clara y exigible)",
        _TipoAccion.ORDINARIA: "Proceso declarativo (ordinario)",
        _TipoAccion.HONORARIOS_PROFESIONALES: "Cobro de honorarios profesionales",
        _TipoAccion.CAMBIARIA_DIRECTA: (
            "Título valor: cobro al deudor principal o su avalista (pagaré, letra)"
        ),
        _TipoAccion.CAMBIARIA_REGRESO_TENEDOR: (
            "Título valor: cobro del tenedor a endosantes (acción de regreso)"
        ),
        _TipoAccion.CAMBIARIA_REGRESO_ENTRE_OBLIGADOS: (
            "Título valor: cobro de quien pagó a los demás obligados"
        ),
    }[tipo_accion]


_ETIQUETA_ACCION_LABORAL: dict[str, str] = {
    "LABORAL_FUERO_SINDICAL_TRABAJADOR": "Fuero sindical: acción del trabajador",
    "LABORAL_FUERO_SINDICAL_EMPLEADOR": "Fuero sindical: acción del empleador",
    "LABORAL_ESTABILIDAD_REFORZADA": "Estabilidad laboral reforzada (reintegro)",
}
_NORMA_ACCION_LABORAL: dict[str, str] = {
    "LABORAL_FUERO_SINDICAL_TRABAJADOR": "Ley 2452 de 2025, art. 298",
    "LABORAL_FUERO_SINDICAL_EMPLEADOR": "Ley 2452 de 2025, art. 298",
    "LABORAL_ESTABILIDAD_REFORZADA": "Ley 2452 de 2025, art. 300",
}


_ETIQUETA_COBRO_COACTIVO = "Cobro coactivo de impuestos"
_NORMA_COBRO_COACTIVO = "Estatuto Tributario, art. 817"


def _texto_plazo(meses: int) -> str:
    if meses % 12 == 0:
        anios = meses // 12
        return "1 año" if anios == 1 else f"{anios} años"
    return "1 mes" if meses == 1 else f"{meses} meses"


def descripcion_termino(
    valor: str | None,
    fecha_exigibilidad: date,
    hoy: date | None = None,
    *,
    fecha_radicacion_demanda: date | None = None,
    fecha_reclamo_escrito: date | None = None,
    fecha_reconocimiento: date | None = None,
    dias_suspension: int = 0,
) -> str:
    """Término que el sistema aplica para `valor` (lo que guarda el combo "Tipo de
    proceso"; None = proceso ejecutivo, el mismo supuesto del Dashboard desde el
    Sprint 61). Ejemplo: "Prescripción de 5 años (Código Civil, art. 2536). Vence el
    02/01/2029." El plazo sale del parámetro vigente del despacho; si la base no
    está disponible se usa el plazo del catálogo y se omite la fecha."""
    from app.engine.labor.prescripcion_laboral import (
        ACCIONES_LABORALES_POR_VALOR,
        calcular_prescripcion_con_fechas_registradas,
    )
    from app.engine.tax.prescripcion_tributaria import (
        PLAZO_ANIOS,
        VALOR_COBRO_COACTIVO,
        calcular_prescripcion_tributaria,
    )
    from app.engine.temporal.prescripcion import (
        CLAVE_POR_TIPO_ACCION,
        PLAZOS_CADUCIDAD_MESES_CONOCIDOS,
        PLAZOS_PRESCRIPCION_MESES,
        calcular_caducidad,
        calcular_prescripcion,
    )
    from app.engine.temporal.prescripcion import (
        TipoAccion as _TipoAccion,
    )
    from app.services.parametro_service import get_parametro

    valor = valor or _TipoAccion.EJECUTIVA.value
    if valor == VALOR_COBRO_COACTIVO:
        vence = calcular_prescripcion_tributaria(fecha_exigibilidad).fecha_vencimiento
        return (
            f"Prescripción de {_texto_plazo(PLAZO_ANIOS * 12)} ({_NORMA_COBRO_COACTIVO}). "
            f"Vence el {vence.strftime('%d/%m/%Y')}. Se cuenta desde la fecha de origen, sin "
            "interrupciones: si hubo mandamiento de pago, concordato o liquidación forzosa, "
            "el vencimiento real es posterior."
        )
    if valor in ACCIONES_LABORALES_POR_VALOR:
        resultado, estimada = calcular_prescripcion_con_fechas_registradas(
            fecha_exigibilidad,
            hoy or date.today(),
            ACCIONES_LABORALES_POR_VALOR[valor],
            fecha_radicacion_demanda=fecha_radicacion_demanda,
            fecha_reclamo_escrito=fecha_reclamo_escrito,
            fecha_reconocimiento=fecha_reconocimiento,
            dias_suspension=dias_suspension,
        )
        nota = (
            "El régimen se toma con la fecha de hoy como radicación de la demanda."
            if estimada
            else "El régimen se toma con la fecha de radicación registrada."
        )
        return (
            f"Prescripción de {_texto_plazo(resultado.plazo_meses)} "
            f"({_NORMA_ACCION_LABORAL[valor]}). Vence el "
            f"{resultado.fecha_vencimiento.strftime('%d/%m/%Y')}. {nota}"
        )
    if valor in {tipo.value for tipo in _TipoAccion}:
        tipo = _TipoAccion(valor)
        clase = "Prescripción"
        clave = CLAVE_POR_TIPO_ACCION[tipo]
        meses_catalogo = PLAZOS_PRESCRIPCION_MESES[tipo]
        norma = _NORMA_TIPO_ACCION.get(valor)

        def _vence():
            return calcular_prescripcion(fecha_exigibilidad, tipo)
    elif valor in PLAZOS_CADUCIDAD_MESES_CONOCIDOS:
        clase = "Caducidad"
        clave = f"CADUCIDAD_{valor}_MESES"
        meses_catalogo = PLAZOS_CADUCIDAD_MESES_CONOCIDOS[valor]
        norma = _NORMA_CADUCIDAD.get(valor)

        def _vence():
            return calcular_caducidad(fecha_exigibilidad, valor)
    else:
        return "Sin término conocido para este tipo de proceso."

    try:
        meses = int(get_parametro(clave, fecha_exigibilidad))
        vence = _vence()
    except Exception:  # noqa: BLE001 -- sin base o sin parámetro: se informa el catálogo.
        meses, vence = meses_catalogo, None
    texto = f"{clase} de {_texto_plazo(meses)} ({norma or 'plazo del catálogo del despacho'})."
    if vence is not None:
        texto += f" Vence el {vence.strftime('%d/%m/%Y')}."
    return texto


def opciones_tipo_accion_proceso_por_area(area: AreaDerecho) -> list[tuple[str, str]]:
    """(valor_a_guardar, etiqueta) para el combo "Tipo de acción/proceso" del
    formulario de Obligacion (Sprint 61), filtrado a lo relevante para `area`
    reutilizando el mapeo ya aprobado AREA_UNIDAD_POR_CLAVE (Sprint 57).
    `valor_a_guardar` es TipoAccion.value (prescripcion, minuscula) o la clave
    cruda de PLAZOS_CADUCIDAD_MESES_CONOCIDOS (caducidad, mayuscula) -- no hay
    colision posible entre los dos catalogos.

    Import perezoso de app.engine.temporal.prescripcion (no al inicio del
    modulo): prescripcion.py importa app.services.parametro_service, que a su
    vez importa serializar_areas de este mismo modulo -- un import a nivel de
    modulo aqui crearia un ciclo (areas_parametro -> prescripcion ->
    parametro_service -> areas_parametro)."""
    from app.engine.temporal.prescripcion import (
        CLAVE_POR_TIPO_ACCION,
        PLAZOS_CADUCIDAD_MESES_CONOCIDOS,
    )

    opciones: list[tuple[str, str]] = []
    for tipo_accion, clave in CLAVE_POR_TIPO_ACCION.items():
        areas_clave, _ = AREA_UNIDAD_POR_CLAVE.get(clave, ([], ""))
        if area in areas_clave:
            opciones.append((tipo_accion.value, _etiqueta_tipo_accion(tipo_accion)))
    for clave_caducidad in PLAZOS_CADUCIDAD_MESES_CONOCIDOS:
        clave_parametro = f"CADUCIDAD_{clave_caducidad}_MESES"
        areas_clave, _ = AREA_UNIDAD_POR_CLAVE.get(clave_parametro, ([], ""))
        if area in areas_clave:
            opciones.append((clave_caducidad, _ETIQUETA_CADUCIDAD[clave_caducidad]))
    if area is AreaDerecho.LABORAL:
        opciones.extend(
            (valor, _ETIQUETA_ACCION_LABORAL[valor]) for valor in _ETIQUETA_ACCION_LABORAL
        )
    if area is AreaDerecho.TRIBUTARIO:
        from app.engine.tax.prescripcion_tributaria import VALOR_COBRO_COACTIVO

        opciones.append((VALOR_COBRO_COACTIVO, _ETIQUETA_COBRO_COACTIVO))
    return opciones
