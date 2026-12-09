"""Requisitos legales que se revisan ANTES de generar un escrito (cero tokens).

Cada regla mira el contexto ya armado del caso y devuelve requisitos incumplidos:
`bloqueante` (sin eso el escrito sería inadmisible o falso) o `advertencia` (revisar).
Un formato declara sus reglas al subirse; si no declara, se usan las de su tipo.

Fuentes: CGP art. 82 (requisitos de la demanda), art. 84 (anexos), art. 422 (título
ejecutivo); Ley 2213 de 2022 arts. 5, 6 y 8 (poder, canal digital, notificación);
Decreto 2591 de 1991 arts. 14 y 37 (tutela); Ley 1755 de 2015 (petición);
Ley 1098 de 2006 art. 24 (alimentos de niños, niñas y adolescentes).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Requisito:
    regla: str
    nivel: str  # bloqueante | advertencia
    mensaje: str


Regla = Callable[[dict[str, Any]], list[Requisito]]


def _dato(ctx: dict[str, Any], clave: str) -> str:
    return str((ctx.get("datos") or {}).get(clave) or "").strip()


def _anexo(ctx: dict[str, Any], categoria: str) -> bool:
    return any(a.get("categoria") == categoria for a in ctx.get("anexos", []))


def art82_cgp(ctx: dict[str, Any]) -> list[Requisito]:
    r: list[Requisito] = []
    caso, dte, ddo, abogado = (
        ctx.get(k, {}) for k in ("caso", "demandante", "demandado", "abogado")
    )
    if not (caso.get("ciudad_juzgado") or caso.get("juzgado")):
        r.append(
            Requisito(
                "art82_cgp",
                "bloqueante",
                "Falta designar el juez o la ciudad del juzgado (CGP art. 82 num. 1).",
            )
        )
    if not dte.get("nombre") or dte.get("documento") == "documento por informar":
        r.append(
            Requisito(
                "art82_cgp",
                "bloqueante",
                "Falta el nombre o el documento del demandante (CGP art. 82 num. 2).",
            )
        )
    if not ddo.get("nombre"):
        r.append(
            Requisito(
                "art82_cgp", "bloqueante", "Falta el nombre del demandado (CGP art. 82 num. 2)."
            )
        )
    if not ctx.get("hechos"):
        r.append(
            Requisito("art82_cgp", "bloqueante", "No hay hechos numerados (CGP art. 82 num. 5).")
        )
    if not ctx.get("normas"):
        r.append(
            Requisito(
                "art82_cgp", "advertencia", "No hay fundamentos de derecho (CGP art. 82 num. 8)."
            )
        )
    r += notificaciones(ctx)
    if not (abogado.get("documento") and abogado.get("tarjeta")):
        r.append(
            Requisito(
                "art82_cgp",
                "bloqueante",
                "Faltan la cédula o la tarjeta profesional del apoderado (configure el despacho).",
            )
        )
    if not ctx.get("anexos"):
        r.append(
            Requisito(
                "art82_cgp",
                "advertencia",
                "El caso no tiene anexos cargados: revise pruebas y anexos "
                "(CGP arts. 82 num. 6 y 84).",
            )
        )
    return r


def notificaciones(ctx: dict[str, Any]) -> list[Requisito]:
    ddo = ctx.get("demandado", {})
    if not (ddo.get("direccion") or ddo.get("correo")):
        return [
            Requisito(
                "notificaciones",
                "bloqueante",
                "Falta dirección física o electrónica de notificación del demandado "
                "(CGP art. 82 num. 10; Ley 2213 de 2022, art. 6).",
            )
        ]
    if ddo.get("correo") and not ddo.get("direccion"):
        return [
            Requisito(
                "notificaciones",
                "advertencia",
                "Solo hay correo del demandado: informe cómo se obtuvo y aporte la "
                "evidencia (Ley 2213 de 2022, art. 8).",
            )
        ]
    return []


def art422_cgp(ctx: dict[str, Any]) -> list[Requisito]:
    r: list[Requisito] = []
    if not (
        _dato(ctx, "titulo_ejecutivo")
        or _dato(ctx, "documento_obligacion")
        or _dato(ctx, "clase_titulo")
    ):
        r.append(
            Requisito(
                "art422_cgp", "bloqueante", "Falta identificar el título ejecutivo (CGP art. 422)."
            )
        )
    exigible = any(
        _dato(ctx, c)
        for c in (
            "fecha_exigibilidad",
            "fecha_vencimiento",
            "cuotas_adeudadas_desde",
            "fecha_titulo",
        )
    )
    if not exigible:
        r.append(
            Requisito(
                "art422_cgp",
                "bloqueante",
                "Falta la fecha desde la cual la obligación es exigible.",
            )
        )
    if not ctx.get("liquidacion"):
        r.append(
            Requisito(
                "art422_cgp",
                "bloqueante",
                "La demanda ejecutiva necesita la liquidación de lo adeudado.",
            )
        )
    if not _anexo(ctx, "titulo_ejecutivo"):
        r.append(
            Requisito(
                "art422_cgp",
                "advertencia",
                "No hay un anexo marcado como «título ejecutivo» (CGP art. 84).",
            )
        )
    return r


def alimentos_nna(ctx: dict[str, Any]) -> list[Requisito]:
    r: list[Requisito] = []
    menores = ctx.get("alimentarios", [])
    if not menores:
        r.append(
            Requisito(
                "alimentos_nna", "bloqueante", "Falta el niño, niña o adolescente beneficiario."
            )
        )
    elif any(not m.get("fecha_nacimiento") for m in menores):
        r.append(
            Requisito(
                "alimentos_nna",
                "bloqueante",
                "Falta la fecha de nacimiento de un beneficiario (define hasta "
                "cuándo se deben alimentos).",
            )
        )
    if not _anexo(ctx, "registro_civil"):
        r.append(
            Requisito(
                "alimentos_nna",
                "advertencia",
                "Falta el registro civil de nacimiento como anexo (prueba del parentesco).",
            )
        )
    return r


def tutela_d2591(ctx: dict[str, Any]) -> list[Requisito]:
    r: list[Requisito] = []
    for clave, texto in (
        ("derechos_vulnerados", "los derechos fundamentales vulnerados"),
        ("accion_u_omision", "la acción u omisión que vulnera"),
        ("pretension_tutela", "lo que se pide al juez"),
    ):
        if not _dato(ctx, clave):
            r.append(
                Requisito(
                    "tutela_d2591", "bloqueante", f"Falta {texto} (Decreto 2591 de 1991, art. 14)."
                )
            )
    if _dato(ctx, "juramento_no_otra_tutela") != "si":
        r.append(
            Requisito(
                "tutela_d2591",
                "bloqueante",
                "Falta confirmar que no se ha presentado otra tutela por los mismos "
                "hechos (Decreto 2591 de 1991, art. 37).",
            )
        )
    if not ctx.get("demandado", {}).get("nombre"):
        r.append(
            Requisito("tutela_d2591", "bloqueante", "Falta la autoridad o particular accionado.")
        )
    return r


def peticion_l1755(ctx: dict[str, Any]) -> list[Requisito]:
    r: list[Requisito] = []
    if not ctx.get("demandado", {}).get("nombre"):
        r.append(
            Requisito("peticion_l1755", "bloqueante", "Falta el destinatario de la petición.")
        )
    if not _dato(ctx, "objeto_peticion"):
        r.append(Requisito("peticion_l1755", "bloqueante", "Falta el objeto de la petición."))
    dte = ctx.get("demandante", {})
    if not (dte.get("direccion") or dte.get("correo")):
        r.append(
            Requisito(
                "peticion_l1755",
                "bloqueante",
                "Falta la dirección o el correo donde se recibirá la respuesta.",
            )
        )
    return r


def poder(ctx: dict[str, Any]) -> list[Requisito]:
    abogado = ctx.get("abogado", {})
    r: list[Requisito] = []
    if not abogado.get("tarjeta"):
        r.append(Requisito("poder", "bloqueante", "Falta la tarjeta profesional del apoderado."))
    if not (abogado.get("correo") or ctx.get("despacho", {}).get("correo")):
        r.append(
            Requisito(
                "poder",
                "advertencia",
                "Falta el correo del apoderado inscrito en el Registro Nacional de "
                "Abogados (Ley 2213 de 2022, art. 5).",
            )
        )
    return r


def radicado(ctx: dict[str, Any]) -> list[Requisito]:
    if not ctx.get("caso", {}).get("radicado"):
        return [
            Requisito(
                "radicado",
                "advertencia",
                "El caso no tiene radicado: un memorial al juez debe citarlo.",
            )
        ]
    return []


def liquidacion(ctx: dict[str, Any]) -> list[Requisito]:
    if not ctx.get("liquidacion"):
        return [Requisito("liquidacion", "bloqueante", "No hay liquidación calculada.")]
    return radicado(ctx)


REGLAS: dict[str, Regla] = {
    "art82_cgp": art82_cgp,
    "art422_cgp": art422_cgp,
    "alimentos_nna": alimentos_nna,
    "tutela_d2591": tutela_d2591,
    "peticion_l1755": peticion_l1755,
    "poder": poder,
    "radicado": radicado,
    "liquidacion": liquidacion,
    "notificaciones": notificaciones,
}


def revisar(reglas: tuple[str, ...] | list[str], ctx: dict[str, Any]) -> list[Requisito]:
    """Aplica las reglas (las desconocidas se informan, no se ignoran en silencio)."""
    salida: list[Requisito] = []
    vistos: set[str] = set()
    for clave in reglas:
        regla = REGLAS.get(clave)
        if regla is None:
            salida.append(Requisito(clave, "advertencia", f"Regla desconocida: {clave}."))
            continue
        for req in regla(ctx):
            if req.mensaje not in vistos:
                vistos.add(req.mensaje)
                salida.append(req)
    return salida
