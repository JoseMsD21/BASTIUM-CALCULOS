"""Plantillas base de Bastium: texto jurídico con variables, una por tipo de escrito.

Son puntos de partida: el despacho las revisa y edita en Word (su copia en la carpeta de
datos manda sobre esta). `revisada_por_despacho = False` se muestra en la pantalla y en el
informe del verificador hasta que el abogado las apruebe.

Estilo (guía de Bastium): frases cortas, sujeto-verbo-predicado, hechos numerados, sin
adjetivos innecesarios; empático en familia y tutela. Las cifras vienen siempre del motor,
en número y en letras.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.gestor.documentos.ooxml import BORGONA, Documento, control, parrafo, salto_pagina, tabla

S, T, D = "Seccion", "Titulo", "Destinatario"


@dataclass(frozen=True)
class PlantillaBase:
    clave: str
    titulo: str
    requiere_liquidacion: bool
    construir: Callable[[], Documento]
    revisada_por_despacho: bool = False


def _destinatario(autoridad: str) -> list[str]:
    return [
        parrafo("Señor", D),
        parrafo(autoridad, D, negrita=True),
        parrafo("E. S. D.", D),
        parrafo(""),
    ]


def _referencia(clase: str) -> list[str]:
    return [
        parrafo(f"Referencia: {clase}", D, negrita=True),
        parrafo("Demandante: {{ demandante.nombre }} ({{ demandante.documento }})", D),
        parrafo("Demandado: {{ demandado.nombre }} ({{ demandado.documento }})", D),
        control("if caso.radicado"),
        parrafo("Radicado: {{ caso.radicado }}", D),
        control("endif"),
        parrafo(""),
    ]


def _apoderado_actua_por(representa: str) -> str:
    return (
        "{{ abogado.nombre }}, {{ abogado.identificado }} con cédula de ciudadanía "
        "{{ abogado.documento }} y tarjeta profesional {{ abogado.tarjeta }} del Consejo "
        "Superior de la Judicatura, en calidad de apoderado judicial de "
        "{{ demandante.art }} {{ demandante.tratamiento }} {{ demandante.nombre }}, "
        "{{ demandante.mayor }}{{ demandante.identificado }} con {{ demandante.documento }}"
        f"{representa}, respetuosamente presento "
    )


def _hechos() -> list[str]:
    return [
        parrafo("Hechos", S),
        control("for h in hechos"),
        parrafo("{{ loop.index }}. {{ h }}"),
        control("endfor"),
    ]


def _fundamentos() -> list[str]:
    return [
        parrafo("Fundamentos de derecho", S),
        control("for n in normas"),
        parrafo("• {{ n }}."),
        control("endfor"),
    ]


def _notificaciones() -> list[str]:
    return [
        parrafo("Notificaciones", S),
        parrafo(
            "Demandante: {{ demandante.direccion or 'dirección por informar' }}"
            "{% if demandante.correo %}; correo electrónico {{ demandante.correo }}"
            "{% endif %}."
        ),
        parrafo(
            "Demandado: {{ demandado.direccion or 'dirección por informar' }}"
            "{% if demandado.correo %}; correo electrónico {{ demandado.correo }}"
            "{% endif %}."
        ),
        control("if demandado.correo"),
        parrafo(
            "Afirmo bajo la gravedad del juramento que la dirección electrónica del "
            "demandado es la que utiliza, y que la obtuve de la información suministrada por "
            "mi poderdante (Ley 2213 de 2022, art. 8)."
        ),
        control("endif"),
        parrafo("Apoderado: {{ abogado.correo or despacho.correo }}."),
    ]


def _firma() -> list[str]:
    return [
        parrafo(""),
        parrafo("Atentamente,"),
        parrafo(""),
        parrafo(""),
        parrafo("{{ abogado.nombre }}", negrita=True),
        parrafo("C. C. {{ abogado.documento }} · T. P. {{ abogado.tarjeta }} del C. S. de la J."),
        parrafo("{{ despacho.nombre }}"),
    ]


def _tabla_liquidacion() -> list[str]:
    return [
        control("if liquidacion"),
        salto_pagina(),
        parrafo("Liquidación anexa", S),
        parrafo(
            "Interés legal del {{ liquidacion.tasa }} anual ({{ liquidacion.norma }}), "
            "calculado por el motor determinista de Bastium con corte al "
            "{{ liquidacion.corte }}. Base 365 días; redondeo una vez por tramo "
            "(ROUND_HALF_UP). Imputación de abonos: costas, intereses y capital."
        ),
        tabla(
            ["Fecha", "Concepto", "Interés del tramo", "Abono", "Saldo total"],
            [
                "{{ fila.fecha }}",
                "{{ fila.concepto }}",
                "{{ fila.interes }}",
                "{{ fila.abono }}",
                "{{ fila.saldo }}",
            ],
            [1300, 3400, 1700, 1500, 1900],
            "for fila in liquidacion.filas",
            {2, 3, 4},
        ),
        parrafo(""),
        parrafo("Capital: {{ liquidacion.capital.legal }}."),
        parrafo("Intereses: {{ liquidacion.intereses.legal }}."),
        control("if liquidacion.abonos.valor"),
        parrafo("Abonos imputados: {{ liquidacion.abonos.legal }}."),
        control("endif"),
        parrafo(
            "Saldo total al {{ liquidacion.corte }}: {{ liquidacion.saldo.legal }}.", negrita=True
        ),
        parrafo(
            "Huella de verificación SHA-256 de la liquidación: {{ liquidacion.huella }}. "
            "Prueba que las cifras no cambiaron desde su cálculo; se reproduce con los "
            "mismos datos de entrada.",
            color=BORGONA,
        ),
        control("endif"),
    ]


def demanda_ejecutiva_alimentos() -> Documento:
    d = Documento()
    d.agregar(*_destinatario("JUEZ DE FAMILIA DE {{ caso.ciudad_juzgado|upper }} (REPARTO)"))
    d.agregar(*_referencia("Demanda ejecutiva de alimentos"))
    d.agregar(
        parrafo(
            _apoderado_actua_por(
                ", quien actúa en representación legal de {{ alimentarios_texto }}"
            )
            + "demanda ejecutiva de alimentos contra {{ demandado.art }} "
            "{{ demandado.tratamiento }} {{ demandado.nombre }}, "
            "{{ demandado.identificado }} con {{ demandado.documento }}, con "
            "fundamento en los siguientes:"
        )
    )
    d.agregar(*_hechos())
    d.agregar(
        parrafo("Pretensiones", S),
        parrafo(
            "1. Librar mandamiento de pago a favor de {{ alimentarios_texto }} y en contra "
            "de {{ demandado.nombre }} por {{ liquidacion.capital.legal }}, valor de las "
            "cuotas alimentarias causadas y no pagadas entre el {{ liquidacion.primera }} y "
            "el {{ liquidacion.ultima }}, según la liquidación anexa."
        ),
        parrafo(
            "2. Ordenar el pago de los intereses legales del 6 % anual sobre cada cuota, "
            "desde el día siguiente a su vencimiento y hasta el pago total (Código Civil, "
            "art. 1617). Al {{ liquidacion.corte }} suman {{ liquidacion.intereses.legal }}."
        ),
        parrafo(
            "3. Librar mandamiento por las cuotas que se causen durante el proceso, con sus "
            "intereses, conforme al título ejecutivo."
        ),
        parrafo("4. Condenar al demandado en costas y agencias en derecho."),
        parrafo("Medidas cautelares", S),
        parrafo(
            "En escrito separado solicito el embargo y retención de hasta el cincuenta por "
            "ciento (50 %) del salario y prestaciones del demandado (Ley 1098 de 2006, "
            "art. 130){% if datos.salario_o_ingresos_demandado %}. Información disponible "
            "sobre sus ingresos: {{ datos.salario_o_ingresos_demandado }}{% endif %}."
        ),
    )
    d.agregar(*_fundamentos())
    d.agregar(
        parrafo("Competencia", S),
        parrafo(
            "Es usted competente por la naturaleza del asunto y el domicilio de "
            "{{ alimentarios_texto }}: {{ proceso.competencia }}."
        ),
        parrafo("Pruebas y anexos", S),
        parrafo(
            "1. {{ datos.titulo_ejecutivo }} del {{ f.fecha_titulo.larga }}, suscrita ante "
            "{{ datos.autoridad_titulo }}, que fija la cuota de "
            "{{ m.cuota_mensual.legal }} mensuales."
        ),
        parrafo("2. Registro civil de nacimiento de {{ alimentarios_texto }}."),
        parrafo("3. Liquidación del crédito con huella de verificación."),
        parrafo("4. Poder especial y documento de identidad de la demandante."),
    )
    d.agregar(*_notificaciones())
    d.agregar(*_firma())
    d.agregar(*_tabla_liquidacion())
    return d


def demanda_fijacion_alimentos() -> Documento:
    d = Documento()
    d.agregar(*_destinatario("JUEZ DE FAMILIA DE {{ caso.ciudad_juzgado|upper }} (REPARTO)"))
    d.agregar(*_referencia("Proceso verbal sumario de fijación de cuota alimentaria"))
    d.agregar(
        parrafo(
            _apoderado_actua_por(
                ", quien actúa en representación legal de {{ alimentarios_texto }}"
            )
            + "demanda de fijación de cuota alimentaria contra {{ demandado.art }} "
            "{{ demandado.tratamiento }} {{ demandado.nombre }}, "
            "{{ demandado.identificado }} con {{ demandado.documento }}, "
            "{{ datos.parentesco }} de {{ alimentarios_texto }}."
        )
    )
    d.agregar(*_hechos())
    d.agregar(
        parrafo("Pretensiones", S),
        parrafo(
            "1. Fijar a cargo de {{ demandado.nombre }} una cuota alimentaria mensual de "
            "{{ m.cuota_pretendida.legal }} a favor de {{ alimentarios_texto }}, "
            "reajustable cada año en el porcentaje de aumento del salario mínimo."
        ),
        parrafo(
            "2. Fijar provisionalmente la cuota desde la admisión de la demanda (Ley 1098 "
            "de 2006, art. 129)."
        ),
        parrafo("3. Condenar al demandado en costas."),
        parrafo("Necesidades y capacidad económica", S),
        parrafo(
            "Los gastos mensuales de {{ alimentarios_texto }} ascienden a "
            "{{ m.gastos_mensuales.legal }}. Sobre los ingresos del demandado se conoce: "
            "{{ datos.ingresos_demandado }}."
        ),
        parrafo("Requisito de procedibilidad", S),
        parrafo(
            "La conciliación se intentó sin acuerdo el "
            "{{ f.fecha_conciliacion_fallida.larga }} "
            "(Ley 2220 de 2022). Se anexa la constancia."
        ),
    )
    d.agregar(*_fundamentos())
    d.agregar(*_notificaciones())
    d.agregar(*_firma())
    return d


def demanda_ejecutiva_singular() -> Documento:
    d = Documento()
    d.agregar(*_destinatario("JUEZ CIVIL DE {{ caso.ciudad_juzgado|upper }} (REPARTO)"))
    d.agregar(*_referencia("Demanda ejecutiva singular"))
    d.agregar(
        parrafo(
            _apoderado_actua_por("") + "demanda ejecutiva contra {{ demandado.art }} "
            "{{ demandado.tratamiento }} {{ demandado.nombre }}, "
            "{{ demandado.identificado }} con {{ demandado.documento }}."
        )
    )
    d.agregar(*_hechos())
    d.agregar(
        parrafo("Pretensiones", S),
        parrafo("1. Librar mandamiento de pago por {{ liquidacion.capital.legal }} de capital."),
        parrafo(
            "2. Por los intereses causados desde la exigibilidad y hasta el pago total, "
            "que al {{ liquidacion.corte }} suman {{ liquidacion.intereses.legal }}."
        ),
        parrafo("3. Condenar al demandado en costas."),
    )
    d.agregar(*_fundamentos())
    d.agregar(
        parrafo("Pruebas y anexos", S),
        parrafo("1. {{ datos.documento_obligacion }}."),
        parrafo("2. Liquidación con huella de verificación."),
        parrafo("3. Poder especial."),
    )
    d.agregar(*_notificaciones())
    d.agregar(*_firma())
    d.agregar(*_tabla_liquidacion())
    return d


def liquidacion_credito() -> Documento:
    d = Documento()
    d.agregar(*_destinatario("{{ caso.juzgado|upper or 'JUEZ DE CONOCIMIENTO' }}"))
    d.agregar(*_referencia("Liquidación del crédito (CGP, art. 446)"))
    d.agregar(
        parrafo(
            _apoderado_actua_por("") + "la liquidación del crédito con corte al "
            "{{ liquidacion.corte }}, para que se dé el traslado de ley y se apruebe."
        ),
        parrafo(
            "La liquidación aplica el interés legal ordenado en el mandamiento de "
            "pago y los abonos reportados, imputados primero a costas, luego a "
            "intereses y por último a capital."
        ),
    )
    d.agregar(*_tabla_liquidacion())
    d.agregar(*_firma())
    return d


def poder_especial() -> Documento:
    d = Documento()
    d.agregar(
        *_destinatario(
            "{{ caso.juzgado|upper or 'JUEZ ' ~ proceso.area_nombre|upper ~ "
            "' DE ' ~ caso.ciudad_juzgado|upper ~ ' (REPARTO)' }}"
        )
    )
    d.agregar(parrafo("Poder especial", T))
    d.agregar(
        parrafo(
            "{{ demandante.nombre }}, {{ demandante.mayor }}"
            "{{ demandante.identificado }} con {{ demandante.documento }}, confiero "
            "poder especial, amplio y suficiente a {{ abogado.nombre }}, "
            "{{ abogado.identificado }} con cédula de "
            "ciudadanía {{ abogado.documento }} y tarjeta profesional "
            "{{ abogado.tarjeta }}, para que en mi nombre{% if alimentarios %} y en "
            "representación de {{ alimentarios_texto }}{% endif %} inicie y lleve hasta "
            "su terminación el proceso de {{ proceso.nombre|lower }} contra "
            "{{ demandado.nombre }}, {{ demandado.identificado }} con "
            "{{ demandado.documento }}."
        ),
        parrafo(
            "Mi apoderado queda facultado para recibir, conciliar, transigir, desistir, "
            "sustituir, reasumir, presentar recursos y todo lo necesario para el "
            "cumplimiento de este mandato (CGP, art. 77)."
        ),
        parrafo(
            "Correo electrónico del apoderado inscrito en el Registro Nacional de "
            "Abogados: {{ abogado.correo or despacho.correo }} (Ley 2213 de 2022, "
            "art. 5)."
        ),
        parrafo(""),
        parrafo("Otorga,"),
        parrafo(""),
        parrafo("{{ demandante.nombre }}", negrita=True),
        parrafo("{{ demandante.documento }}"),
        parrafo(""),
        parrafo("Acepto,"),
        parrafo(""),
        parrafo("{{ abogado.nombre }}", negrita=True),
        parrafo("T. P. {{ abogado.tarjeta }} del C. S. de la J."),
    )
    return d


def accion_tutela() -> Documento:
    d = Documento()
    d.agregar(*_destinatario("JUEZ DE LA REPÚBLICA (REPARTO) DE {{ caso.ciudad_juzgado|upper }}"))
    d.agregar(
        parrafo("Referencia: Acción de tutela", D, negrita=True),
        parrafo("Accionante: {{ demandante.nombre }} ({{ demandante.documento }})", D),
        parrafo("Accionado: {{ demandado.nombre }}", D),
        parrafo(""),
    )
    d.agregar(
        parrafo(
            "{{ demandante.nombre }}, {{ demandante.mayor }}"
            "{{ demandante.identificado }} con {{ demandante.documento }}, presento "
            "acción de tutela contra "
            "{{ demandado.nombre }} para proteger mis derechos fundamentales a "
            "{{ datos.derechos_vulnerados }} (Constitución Política, art. 86; Decreto "
            "2591 de 1991)."
        )
    )
    d.agregar(*_hechos())
    d.agregar(
        parrafo("Derechos vulnerados", S),
        parrafo("{{ datos.derechos_vulnerados }}."),
        parrafo("Lo que hizo o dejó de hacer la entidad: {{ datos.accion_u_omision }}."),
        parrafo("Procedencia", S),
        parrafo(
            "Inmediatez: la vulneración ocurre desde el {{ f.fecha_vulneracion.larga }} y "
            "continúa."
        ),
        parrafo(
            "Subsidiariedad: {{ datos.otro_medio or 'no existe otro medio judicial eficaz "
            "e idóneo para proteger los derechos invocados con la urgencia que el caso "
            "exige' }}."
        ),
        parrafo("Pretensiones", S),
        parrafo("{{ datos.pretension_tutela }}"),
        parrafo("Juramento", S),
        parrafo(
            "Bajo la gravedad del juramento afirmo que no he presentado otra acción de tutela "
            "por los mismos hechos y derechos (Decreto 2591 de 1991, art. 37)."
        ),
    )
    d.agregar(*_fundamentos())
    d.agregar(
        parrafo("Notificaciones", S),
        parrafo(
            "Accionante: {{ demandante.direccion or '' }} {{ demandante.correo or '' }}"
            " {{ demandante.telefono or '' }}."
        ),
        parrafo(
            "Accionado: {{ demandado.direccion or 'dirección por informar' }}"
            "{% if demandado.correo %}; {{ demandado.correo }}{% endif %}."
        ),
        parrafo(""),
        parrafo("Atentamente,"),
        parrafo(""),
        parrafo("{{ demandante.nombre }}", negrita=True),
        parrafo("{{ demandante.documento }}"),
    )
    return d


def derecho_peticion() -> Documento:
    d = Documento()
    d.agregar(
        parrafo("{{ ciudad }}, {{ fecha_documento }}", D),
        parrafo(""),
        parrafo("Señores", D),
        parrafo("{{ demandado.nombre|upper }}", D, negrita=True),
        parrafo("{{ demandado.direccion or '' }}", D),
        parrafo(""),
        parrafo(
            "Asunto: Derecho de petición (Constitución Política, art. 23; Ley 1755 de 2015)",
            D,
            negrita=True,
        ),
        parrafo(""),
        parrafo(
            "{{ demandante.nombre }}, {{ demandante.identificado }} con "
            "{{ demandante.documento }}, en ejercicio del derecho fundamental de "
            "petición, solicito:"
        ),
        parrafo("{{ datos.objeto_peticion }}"),
    )
    d.agregar(*_hechos())
    d.agregar(
        parrafo("Plazo de respuesta", S),
        parrafo(
            "La ley fija quince (15) días hábiles para responder, salvo las peticiones "
            "de documentos e información, que deben resolverse en diez (10) días, y las "
            "consultas, en treinta (30) días (Ley 1755 de 2015, art. 14 del CPACA)."
        ),
        parrafo("Notificaciones", S),
        parrafo(
            "Recibo respuesta en {{ demandante.direccion or '' }} {{ demandante.correo or '' }}."
        ),
        parrafo(""),
        parrafo("Atentamente,"),
        parrafo(""),
        parrafo("{{ demandante.nombre }}", negrita=True),
        parrafo("{{ demandante.documento }}"),
    )
    return d


def memorial_impulso() -> Documento:
    d = Documento()
    d.agregar(*_destinatario("{{ caso.juzgado|upper or 'JUEZ DE CONOCIMIENTO' }}"))
    d.agregar(*_referencia("Memorial"))
    d.agregar(
        parrafo(_apoderado_actua_por("") + "este memorial para solicitar:"),
        parrafo(
            "{{ solicitud or 'Se dé impulso al proceso y se resuelvan las solicitudes "
            "pendientes.' }}"
        ),
    )
    d.agregar(*_firma())
    return d


def informe_estado_cliente() -> Documento:
    d = Documento()
    d.agregar(
        parrafo("Informe de estado del caso", T),
        parrafo("{{ ciudad }}, {{ fecha_documento }}", D),
        parrafo(""),
        parrafo("{{ mensaje_estado|saltos }}"),
    )
    return d


PLANTILLAS: dict[str, PlantillaBase] = {
    p.clave: p
    for p in (
        PlantillaBase(
            "demanda_ejecutiva_alimentos",
            "Demanda ejecutiva de alimentos",
            True,
            demanda_ejecutiva_alimentos,
        ),
        PlantillaBase(
            "demanda_fijacion_alimentos",
            "Demanda de fijación de cuota alimentaria",
            False,
            demanda_fijacion_alimentos,
        ),
        PlantillaBase(
            "demanda_ejecutiva_singular",
            "Demanda ejecutiva singular",
            True,
            demanda_ejecutiva_singular,
        ),
        PlantillaBase("liquidacion_credito", "Liquidación del crédito", True, liquidacion_credito),
        PlantillaBase("poder_especial", "Poder especial", False, poder_especial),
        PlantillaBase("accion_tutela", "Acción de tutela", False, accion_tutela),
        PlantillaBase("derecho_peticion", "Derecho de petición", False, derecho_peticion),
        PlantillaBase("memorial_impulso", "Memorial", False, memorial_impulso),
        PlantillaBase(
            "informe_estado_cliente",
            "Informe de estado para el cliente",
            False,
            informe_estado_cliente,
        ),
    )
}


def construir_plantillas(destino: Path, sobrescribir: bool = False) -> list[Path]:
    """Escribe las plantillas base que falten (las editadas por el despacho no se tocan)."""
    hechas = []
    for clave, plantilla in PLANTILLAS.items():
        ruta = destino / f"{clave}.docx"
        if ruta.exists() and not sobrescribir:
            continue
        hechas.append(plantilla.construir().guardar(ruta))
    return hechas
