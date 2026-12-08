"""Extracción sin IA (cero tokens): proceso probable, campos con su frase de respaldo y hechos
ordenados por fecha.

Regla de prudencia: solo se propone un campo cuando UNA frase contiene una palabra clave del
campo y exactamente un valor del tipo correcto (un monto o una fecha). Si hay ambigüedad, el
dato no se propone y llega como pregunta. Todo pasa por la revisión del abogado.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from app.gestor.casos.catalogo import Catalogo, Proceso
from app.gestor.extraccion import pre_extractor
from app.gestor.nucleo.texto import fechas_en, normalizar

# Palabras clave (normalizadas, sin tildes) por campo del catálogo.
CLAVES_CAMPO: dict[str, tuple[str, ...]] = {
    "cuota_mensual": (
        "cuota",
        "mensualidad",
        "alimentos de",
        "cada mes",
        "mensuales",
        "comprometio a pagar",
    ),
    "cuota_vigente": ("cuota actual", "cuota vigente", "paga hoy"),
    "cuota_pretendida": ("pide", "solicita", "pretende", "necesita"),
    "gastos_mensuales": ("gastos", "gasta"),
    "fecha_titulo": ("conciliacion", "acta", "sentencia", "fijo la cuota", "se fijo"),
    "cuotas_adeudadas_desde": (
        "dejo de pagar",
        "no volvio a pagar",
        "no paga desde",
        "desde entonces no",
        "ultima cuota",
    ),
    "capital": ("debe", "presto", "prestamo", "deuda", "capital", "valor ordenado"),
    "fecha_exigibilidad": ("debia pagar", "vencio", "exigible", "plazo para pagar"),
    "canon_mensual": ("canon", "arriendo", "arrendamiento"),
    "fecha_contrato": ("contrato", "firmaron", "firmamos"),
    "fecha_hecho_danoso": ("accidente", "choque", "dano", "lesion", "ocurrio"),
    "fecha_vencimiento": ("vencimiento", "vencia", "vence"),
    "fecha_inicio_relacion": ("empezo a trabajar", "ingreso", "comenzo a laborar", "vinculo"),
    "fecha_terminacion": ("despidio", "despido", "termino el contrato", "renuncio", "retiro"),
    "salario_mensual": ("salario", "sueldo", "ganaba", "devengaba"),
    "fecha_solicitud": ("solicito la pension", "radico la solicitud", "pidio la pension"),
    "fecha_vulneracion": ("negaron", "nego", "no autorizo", "no entregaron", "vulner"),
    "fecha_radicacion": ("radico", "radique", "presento la peticion", "envio la peticion"),
    "fecha_inicio_union": ("empezaron a convivir", "convivencia", "se fueron a vivir"),
    "fecha_separacion": ("se separaron", "separacion", "dejaron de convivir"),
    "fecha_matrimonio": ("se casaron", "matrimonio"),
    "fecha_ultimo_hecho": ("agredio", "golpeo", "amenazo", "ultimo hecho"),
    "fecha_notificacion_acto": ("notificaron la resolucion", "notificado el acto"),
    "fecha_conciliacion_fallida": ("conciliacion fracaso", "no hubo acuerdo", "fallida"),
    "fecha_solicitud_conciliacion": ("solicitud de conciliacion", "pidio conciliar"),
}
# Proceso probable: palabras clave → código del catálogo (la primera coincidencia más fuerte).
CLAVES_PROCESO: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("CONST_TUTELA", ("tutela", "eps", "derecho fundamental", "cirugia", "medicamento")),
    (
        "CONST_DERECHO_PETICION",
        ("derecho de peticion", "no me han respondido", "no responden la peticion"),
    ),
    (
        "FAM_EJECUTIVO_ALIMENTOS",
        (
            "cuota",
            "alimentos",
            "cada mes",
            "papa de mi",
            "mama de mi",
            "manutencion",
            "no volvio a pagar",
        ),
    ),
    ("FAM_VIOLENCIA_INTRAFAMILIAR", ("agredio", "golpeo", "violencia")),
    ("FAM_UNION_MARITAL", ("union marital", "convivimos", "compañero permanente")),
    ("FAM_DIVORCIO", ("divorcio", "divorciar")),
    ("FAM_CUSTODIA", ("custodia",)),
    ("FAM_VISITAS", ("visitas",)),
    ("FAM_FILIACION", ("paternidad",)),
    ("LAB_PENSIONAL", ("pension", "colpensiones", "semanas cotizadas")),
    ("LAB_ORDINARIO", ("despido", "despidio", "liquidacion laboral", "prestaciones", "salario")),
    ("CIV_RESTITUCION_INMUEBLE", ("canon", "arrendatario", "restitucion")),
    ("COM_EJECUTIVO_TITULO_VALOR", ("pagare", "letra de cambio", "cheque")),
    ("CIV_EJECUTIVO_SINGULAR", ("presto", "prestamo", "me debe")),
    ("CIV_RESPONSABILIDAD", ("accidente", "choque", "lesiones")),
    ("ADM_REPARACION_DIRECTA", ("estado", "policia", "ejercito", "hospital publico")),
)
_FRASES = re.compile(r"(?<=[.;!?\n])\s+")
# Abreviaturas que terminan en punto sin cerrar la frase («C.C.», «No.», «Sra.», «art.»).
_ABREVIATURA = re.compile(
    r"\b(?:[A-Za-z]|no|nro|num|sr|sra|dr|dra|art|arts|inc|cra|cl|av|"
    r"mz|apto|aprox|etc|ss|cc|ti|nit)\.$",
    re.IGNORECASE,
)
_DIA_PAGO = re.compile(
    r"(?:los\s+dias?|cada\s+dia|el\s+dia)\s+(\d{1,2})\b"
    r"|(?:los|el)\s+(\d{1,2})\s+de\s+cada\s+mes"
)


@dataclass(frozen=True)
class CampoHeuristico:
    clave: str
    valor: str
    evidencia: str


def frases(texto: str) -> list[tuple[str, int]]:
    """Frases del relato con su posición (para ubicar hallazgos)."""
    salida, inicio = [], 0
    for m in _FRASES.finditer(texto):
        if _ABREVIATURA.search(texto[max(inicio, m.start() - 8) : m.start()]):
            continue
        trozo = texto[inicio : m.start()].strip()
        if trozo:
            salida.append((trozo, inicio))
        inicio = m.end()
    if resto := texto[inicio:].strip():
        salida.append((resto, inicio))
    return salida


def sugerir_proceso(relato: str, catalogo: Catalogo) -> list[tuple[str, int]]:
    """Procesos probables con su puntaje (palabras clave distintas encontradas)."""
    base = normalizar(relato)
    puntajes = [
        (codigo, sum(1 for c in claves if normalizar(c) in base))
        for codigo, claves in CLAVES_PROCESO
        if codigo in catalogo.procesos
    ]
    return sorted([p for p in puntajes if p[1]], key=lambda p: -p[1])


def campos(relato: str, proceso: Proceso) -> list[CampoHeuristico]:
    hallazgos = pre_extractor.extraer(relato)
    propuestos: list[CampoHeuristico] = []
    usados: set[tuple[int, int]] = set()
    lista_frases = frases(relato)
    for campo in proceso.campos:
        if campo.tipo not in {"monto", "fecha", "entero"}:
            continue
        claves = CLAVES_CAMPO.get(campo.clave, ())
        for frase, inicio in lista_frases:
            frase_n = normalizar(frase)
            if not any(normalizar(c) in frase_n for c in claves):
                continue
            fin = inicio + len(frase) + 1
            if campo.tipo == "entero":
                if campo.clave == "dia_pago" and (m := _DIA_PAGO.search(frase_n)):
                    propuestos.append(CampoHeuristico(campo.clave, m[1] or m[2], frase))
                    break
                continue
            tipo = "monto" if campo.tipo == "monto" else "fecha"
            valores = [
                h
                for h in hallazgos
                if h.tipo == tipo and inicio <= h.inicio < fin and (h.inicio, h.fin) not in usados
            ]
            if len(valores) == 1:
                usados.add((valores[0].inicio, valores[0].fin))
                propuestos.append(CampoHeuristico(campo.clave, valores[0].valor, frase))
                break
    if any(c.clave == "cuota_mensual" for c in proceso.campos) and not any(
        p.clave == "dia_pago" for p in propuestos
    ):
        for frase, _ in lista_frases:
            frase_n = normalizar(frase)
            if (m := _DIA_PAGO.search(frase_n)) and 1 <= int(m[1] or m[2]) <= 31:
                propuestos.append(CampoHeuristico("dia_pago", m[1] or m[2], frase))
                break
    return propuestos


_IDENTIFICACION = re.compile(
    r"^(?:soy|me llamo|mi nombre es|mi (?:celular|telefono|correo|"
    r"numero|direccion|cedula))\b"
)


def _es_identificacion(frase: str) -> bool:
    """Datos de contacto o de identidad: van a la ficha, no a los hechos de la demanda."""
    if _IDENTIFICACION.match(normalizar(frase)):
        return True
    tipos = {h.tipo for h in pre_extractor.extraer(frase)}
    return len(frase) < 90 and bool(tipos & {"telefono", "correo"})


def hechos(relato: str) -> list[tuple[str, date | None, str]]:
    """Una frase = un hecho, en orden cronológico.

    Una frase sin fecha hereda, solo para ordenar, la fecha de la frase anterior: así queda
    junto al hecho que la contextualiza y no al final del relato."""
    salida: list[tuple[str, date | None, str]] = []
    claves: list[tuple[date, int]] = []
    ultima = date.min
    for posicion, (frase, _) in enumerate(frases(relato)):
        if len(frase) < 12 or _es_identificacion(frase):
            continue
        validas = [f for f, *_ in fechas_en(frase) if f is not None]
        fecha = validas[0] if validas else None
        ultima = fecha or ultima
        salida.append((frase, fecha, frase))
        claves.append((ultima, posicion))
    orden = sorted(range(len(salida)), key=lambda i: claves[i])
    return [salida[i] for i in orden]
