"""Cliente de la Consulta Nacional Unificada de Procesos de la Rama Judicial.

Contrato usado (el mismo que consume la página pública de consulta): API REST v2 en
`consultaprocesos.ramajudicial.gov.co:448`. Los nombres de campo se leen con tolerancia
porque el portal no publica un contrato formal. TAREA D1-2 del plan del equipo: capturar una
respuesta real con un radicado propio, guardarla en `tests/bastium/datos/` y ajustar aquí si
algún nombre difiere.

Uso responsable (Sprint 123): una consulta por radicado vinculado, con pausa entre consultas,
sin credenciales del abogado, sin resolver CAPTCHAs y sin extracción masiva. Primero se pide
solo la fecha de la última actuación; las actuaciones se descargan únicamente si cambió.
"""

from __future__ import annotations

import time
import urllib.parse
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from app.gestor.vigilancia.http import Transporte, pedir_json, transporte_urllib

URL_BASE = "https://consultaprocesos.ramajudicial.gov.co:448/api/v2"


@dataclass(frozen=True)
class ProcesoPortal:
    id_proceso: str
    radicado: str
    despacho: str
    fecha_ultima_actuacion: date | None
    sujetos: str


@dataclass(frozen=True)
class ActuacionPortal:
    id_externo: str
    fecha: date
    actuacion: str
    anotacion: str
    con_documentos: bool
    cons_actuacion: int = 0  # consecutivo del juzgado: ordena las del mismo día
    fecha_inicial: date | None = None  # inicio del término que fija la actuación, si lo trae
    fecha_final: date | None = None  # fin del término (dato del portal: se contrasta)
    fecha_registro: date | None = None


def _fecha(valor: Any) -> date | None:
    if not valor:
        return None
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def _campo(d: dict[str, Any], *nombres: str, defecto: Any = None) -> Any:
    for nombre in nombres:
        if nombre in d and d[nombre] not in (None, ""):
            return d[nombre]
    return defecto


def interpretar_procesos(datos: dict[str, Any]) -> list[ProcesoPortal]:
    return [
        ProcesoPortal(
            id_proceso=str(_campo(p, "idProceso", "IdProceso", defecto="")),
            radicado=str(_campo(p, "llaveProceso", "LlaveProceso", defecto="")),
            despacho=str(_campo(p, "despacho", "Despacho", defecto="")),
            fecha_ultima_actuacion=_fecha(
                _campo(p, "fechaUltimaActuacion", "FechaUltimaActuacion")
            ),
            sujetos=str(_campo(p, "sujetosProcesales", "SujetosProcesales", defecto="")),
        )
        for p in datos.get("procesos") or datos.get("Procesos") or []
    ]


def interpretar_actuaciones(datos: dict[str, Any]) -> list[ActuacionPortal]:
    salida = []
    for a in datos.get("actuaciones") or datos.get("Actuaciones") or []:
        fecha = _fecha(_campo(a, "fechaActuacion", "FechaActuacion"))
        if fecha is None:
            continue
        consecutivo = _campo(a, "consActuacion", "ConsActuacion", defecto=0)
        salida.append(
            ActuacionPortal(
                id_externo=str(
                    _campo(a, "idRegActuacion", "IdRegActuacion", "consActuacion", defecto="")
                ),
                fecha=fecha,
                actuacion=str(_campo(a, "actuacion", "Actuacion", defecto="")).strip(),
                anotacion=str(_campo(a, "anotacion", "Anotacion", defecto="")).strip(),
                con_documentos=bool(_campo(a, "conDocumentos", "ConDocumentos", defecto=False)),
                cons_actuacion=int(consecutivo) if str(consecutivo).isdigit() else 0,
                fecha_inicial=_fecha(_campo(a, "fechaInicial", "FechaInicial")),
                fecha_final=_fecha(_campo(a, "fechaFinal", "FechaFinal")),
                fecha_registro=_fecha(_campo(a, "fechaRegistro", "FechaRegistro")),
            )
        )
    return sorted(salida, key=lambda x: (x.fecha, x.cons_actuacion))


def proceso_vigente(procesos: list[ProcesoPortal], radicado: str) -> ProcesoPortal | None:
    """Un radicado puede tener varias instancias (primera, segunda): se sigue la que tuvo la
    actuación más reciente."""
    propios = [p for p in procesos if p.radicado == radicado]
    if not propios:
        return None
    return max(propios, key=lambda p: (p.fecha_ultima_actuacion or date.min, p.id_proceso))


class ClienteRamaJudicial:
    def __init__(
        self,
        transporte: Transporte = transporte_urllib,
        pausa: int = 3,
        dormir: Callable[[int], None] = time.sleep,
    ) -> None:
        self._transporte = transporte
        self._pausa = pausa
        self._dormir = dormir
        self._ultima = 0.0

    def _get(self, ruta: str, **parametros: Any) -> dict[str, Any]:
        espera = self._pausa - (time.monotonic() - self._ultima)
        if espera > 0:
            self._dormir(espera)
        url = f"{URL_BASE}/{ruta}"
        if parametros:
            url += "?" + urllib.parse.urlencode(parametros)
        try:
            return pedir_json(
                url,
                None,
                metodo="GET",
                espera=30,
                transporte=self._transporte,
                dormir=self._dormir,
            )
        finally:
            self._ultima = time.monotonic()

    def consultar(self, radicado: str) -> list[ProcesoPortal]:
        datos = self._get(
            "Procesos/Consulta/NumeroRadicacion", numero=radicado, SoloActivos="false", pagina=1
        )
        return interpretar_procesos(datos)

    def actuaciones(self, id_proceso: str, max_paginas: int = 5) -> list[ActuacionPortal]:
        todas: list[ActuacionPortal] = []
        for pagina in range(1, max_paginas + 1):
            datos = self._get(
                f"Proceso/Actuaciones/{urllib.parse.quote(id_proceso)}", pagina=pagina
            )
            todas.extend(interpretar_actuaciones(datos))
            paginacion = datos.get("paginacion") or {}
            if pagina >= int(paginacion.get("cantidadPaginas", 1) or 1):
                break
        return todas
