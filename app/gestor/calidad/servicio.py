"""Indicadores de calidad y mejora continua (ciclo PHVA: planear, hacer, verificar, actuar).

Fuentes, todas locales y ya registradas por los demás módulos:
- `calidad_eventos`: bloqueos del verificador, correcciones del abogado, fuentes de
  vigilancia caídas, riesgos adversariales, fallas de atención al cliente, envíos fallidos.
- `documentos`, `revisiones_adversariales`, `terminos`, `actuaciones`, `contactos`,
  `compromisos` y `consumo_ia`.
Cada evento se cierra con causa raíz y acción de mejora: así el informe mensual muestra qué
falla, cuánto y qué se hizo. Sin contenido de documentos: solo hechos medibles.
"""

from __future__ import annotations

import csv
import io
import json
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado
from app.gestor.plataforma.contexto import Contexto


@dataclass(frozen=True)
class Periodo:
    desde: date
    hasta: date

    @property
    def sql(self) -> tuple[str, str]:
        return self.desde.isoformat(), (self.hasta + timedelta(days=1)).isoformat()


def _porcentaje(parte: int, total: int) -> str:
    """Porcentaje entero redondeado (para lectura humana; no es dinero)."""
    if not total:
        return "—"
    return f"{(parte * 100 + total // 2) // total} %"


def _promedio(suma: int | None, cantidad: int, paso: str) -> str | None:
    """Promedio exacto en Decimal, redondeado a la mitad hacia arriba."""
    if not cantidad or suma is None:
        return None
    valor = (Decimal(suma) / Decimal(cantidad)).quantize(Decimal(paso), ROUND_HALF_UP)
    return format(valor, "f").replace(".", ",")


class ServicioCalidad:
    def __init__(self, ctx: Contexto) -> None:
        self.ctx = ctx

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    def periodo(self, dias: int = 30) -> Periodo:
        hoy = self.ctx.reloj.hoy()
        return Periodo(hoy - timedelta(days=dias), hoy)

    def _uno(self, sql: str, args: tuple[Any, ...] = ()) -> int:
        return int(self._bd.execute(sql, args).fetchone()[0] or 0)

    # ── Indicadores ──────────────────────────────────────────────────────────────────────
    def indicadores(self, periodo: Periodo | None = None) -> dict[str, Any]:
        p = periodo or self.periodo()
        desde, hasta = p.sql
        hoy = self.ctx.reloj.hoy().isoformat()
        documentos = self._uno(
            "SELECT COUNT(*) FROM documentos WHERE creado_en >= ? AND creado_en < ?",
            (desde, hasta),
        )
        primeros = self._bd.execute(
            "SELECT estado FROM documentos WHERE version = 1 AND creado_en >= ? AND creado_en < ?",
            (desde, hasta),
        ).fetchall()
        finales = self._bd.execute(
            "SELECT cambios_json FROM documentos WHERE cambios_json IS NOT NULL AND"
            " creado_en >= ? AND creado_en < ?",
            (desde, hasta),
        ).fetchall()
        correcciones: dict[str, int] = {}
        for f in finales:
            for tipo, n in json.loads(f["cambios_json"]).get("por_tipo", {}).items():
                correcciones[tipo] = correcciones.get(tipo, 0) + int(n)
        riesgos = {
            r["riesgo"]: r["n"]
            for r in self._bd.execute(
                "SELECT riesgo, COUNT(*) AS n FROM revisiones_adversariales WHERE origen ="
                " 'determinista' AND creado_en >= ? AND creado_en < ? GROUP BY riesgo",
                (desde, hasta),
            )
        }
        contactos = self._bd.execute(
            "SELECT COUNT(*) AS n, SUM(calificacion) AS cal, COUNT(calificacion) AS ncal,"
            " SUM(horas_respuesta) AS horas, COUNT(horas_respuesta) AS nhoras,"
            " SUM(falla != '') AS fallas FROM contactos WHERE fecha_hora >= ? AND"
            " fecha_hora < ?",
            (desde, hasta),
        ).fetchone()
        ia = self._bd.execute(
            "SELECT COUNT(*) AS llamadas, SUM(desde_cache) AS cache, SUM(tokens_entrada +"
            " tokens_salida) AS tokens FROM consumo_ia WHERE fecha >= ? AND fecha < ?",
            (desde, hasta),
        ).fetchone()
        return {
            "periodo": {"desde": p.desde.isoformat(), "hasta": p.hasta.isoformat()},
            "documentos": {
                "generados": documentos,
                "verificados_al_primer_intento": _porcentaje(
                    sum(1 for f in primeros if f["estado"] == "verificado"), len(primeros)
                ),
                "bloqueados_al_primer_intento": _porcentaje(
                    sum(1 for f in primeros if f["estado"] == "bloqueado"), len(primeros)
                ),
                "con_version_final": len(finales),
                "correcciones_del_abogado": correcciones,
                "riesgo_contraparte": riesgos,
            },
            "procesal": {
                "terminos_vencidos_sin_cumplir": self._uno(
                    "SELECT COUNT(*) FROM terminos WHERE estado = 'abierto' AND vencimiento < ?"
                    " AND provisional = 0",
                    (hoy,),
                ),
                "terminos_cumplidos": self._uno(
                    "SELECT COUNT(*) FROM terminos WHERE estado = 'cumplido'"
                ),
                "actuaciones_sin_confirmar_mas_de_2_dias": self._uno(
                    "SELECT COUNT(*) FROM actuaciones WHERE estado = 'propuesta' AND"
                    " creado_en < ?",
                    ((self.ctx.reloj.hoy() - timedelta(days=2)).isoformat(),),
                ),
                "fuentes_de_vigilancia_en_pausa": self._uno(
                    "SELECT COUNT(*) FROM vigilancias WHERE circuito_abierto_hasta > ?",
                    (self.ctx.ahora_iso(),),
                ),
            },
            "clientes": {
                "al_dia_en_contacto": self._clientes_al_dia(),
                "contactos": int(contactos["n"] or 0),
                "calificacion_promedio": _promedio(contactos["cal"], contactos["ncal"], "0.1"),
                "horas_respuesta_promedio": _promedio(
                    contactos["horas"], contactos["nhoras"], "1"
                ),
                "fallas_reportadas": int(contactos["fallas"] or 0),
                "compromisos_vencidos": self._uno(
                    "SELECT COUNT(*) FROM compromisos WHERE estado = 'pendiente' AND vence < ?",
                    (hoy,),
                ),
            },
            "ia": {
                "llamadas": int(ia["llamadas"] or 0),
                "desde_cache": int(ia["cache"] or 0),
                "tokens": int(ia["tokens"] or 0),
            },
            "extraccion": self._extraccion(desde, hasta),
            "etapas": self.dias_por_etapa(),
            "errores_por_formato": self._errores_por_formato(desde, hasta),
            "eventos": self.pareto(p),
        }

    def _extraccion(self, desde: str, hasta: str) -> dict[str, Any]:
        """Datos que la extracción propuso con respaldo literal frente a los descartados."""
        propuestos = descartados = relatos = 0
        for f in self._bd.execute(
            "SELECT extraccion_json FROM relatos WHERE extraccion_json IS NOT NULL AND"
            " creado_en >= ? AND creado_en < ?",
            (desde, hasta),
        ):
            datos = json.loads(f["extraccion_json"])
            relatos += 1
            propuestos += len(datos.get("campos", [])) + len(datos.get("partes", []))
            descartados += len(datos.get("descartados", []))
        return {
            "relatos": relatos,
            "datos_propuestos": propuestos,
            "datos_descartados": descartados,
            "descartados_sobre_total": _porcentaje(descartados, propuestos + descartados),
        }

    def _errores_por_formato(self, desde: str, hasta: str) -> list[dict[str, Any]]:
        """Formatos con más bloqueos del verificador: dónde corregir primero."""
        return [
            dict(f)
            for f in self._bd.execute(
                "SELECT d.plantilla, COUNT(*) AS bloqueos FROM calidad_eventos e JOIN documentos d"
                " ON d.id = e.documento_id WHERE e.tipo = 'bloqueo_verificador'"
                " AND e.creado_en >= ?"
                " AND e.creado_en < ? GROUP BY d.plantilla ORDER BY bloqueos DESC LIMIT 10",
                (desde, hasta),
            )
        ]

    def dias_por_etapa(self) -> list[dict[str, Any]]:
        """Días promedio que los casos pasan en cada etapa, por tipo de proceso.

        Se reconstruye de la bitácora inmodificable (cada cambio de etapa queda allí con su
        fecha): la apertura del caso inicia la primera etapa."""
        hoy = self.ctx.reloj.hoy()
        tramos: dict[tuple[str, str], list[int]] = {}
        for caso in self._bd.execute("SELECT id, tipo_proceso, etapa, creado_en FROM casos"):
            eventos = self._bd.execute(
                "SELECT accion, fecha, datos_json FROM bitacora WHERE accion IN ('CREAR',"
                " 'ETAPA') AND entidad = 'caso' AND entidad_id = ? ORDER BY id",
                (str(caso["id"]),),
            ).fetchall()
            inicio = date.fromisoformat(caso["creado_en"][:10])
            etapa_actual = None
            for evento in eventos:
                nueva = json.loads(evento["datos_json"]).get("etapa")
                if evento["accion"] == "CREAR":
                    etapa_actual = nueva
                    continue
                fecha = date.fromisoformat(evento["fecha"][:10])
                tramos.setdefault(
                    (caso["tipo_proceso"], etapa_actual or "sin registro"), []
                ).append((fecha - inicio).days)
                inicio, etapa_actual = fecha, nueva
            tramos.setdefault((caso["tipo_proceso"], etapa_actual or caso["etapa"]), []).append(
                (hoy - inicio).days
            )
        salida = []
        for (proceso, etapa), dias in sorted(tramos.items()):
            salida.append(
                {
                    "proceso": proceso,
                    "etapa": etapa,
                    "casos": len(dias),
                    "dias_promedio": _promedio(sum(dias), len(dias), "1"),
                }
            )
        return salida

    def _clientes_al_dia(self) -> str:
        """Clientes con caso abierto que supieron de su caso dentro de su frecuencia."""
        hoy = self.ctx.reloj.hoy()
        filas = self._bd.execute(
            "SELECT cl.frecuencia_contacto_dias AS frecuencia, (SELECT MAX(fecha_hora) FROM"
            " contactos WHERE cliente_id = cl.id) AS ultimo FROM clientes cl WHERE EXISTS ("
            "SELECT 1 FROM casos WHERE cliente_id = cl.id AND estado = 'abierto')"
        ).fetchall()
        al_dia = sum(
            1
            for f in filas
            if f["ultimo"] and (hoy - date.fromisoformat(f["ultimo"][:10])).days <= f["frecuencia"]
        )
        return _porcentaje(al_dia, len(filas))

    def pareto(self, periodo: Periodo | None = None) -> list[dict[str, Any]]:
        """Tipos de evento ordenados por frecuencia (el 20 % que causa el 80 %)."""
        p = periodo or self.periodo()
        desde, hasta = p.sql
        filas = self._bd.execute(
            "SELECT modulo, tipo, COUNT(*) AS n, SUM(estado != 'cerrado') AS abiertos,"
            " SUM(severidad = 'alta') AS altos FROM calidad_eventos WHERE creado_en >= ? AND"
            " creado_en < ? GROUP BY modulo, tipo ORDER BY n DESC",
            (desde, hasta),
        ).fetchall()
        total = sum(f["n"] for f in filas)
        acumulado = 0
        salida = []
        for f in filas:
            acumulado += f["n"]
            salida.append(
                {
                    "modulo": f["modulo"],
                    "tipo": f["tipo"],
                    "eventos": f["n"],
                    "abiertos": f["abiertos"],
                    "altos": f["altos"],
                    "acumulado": _porcentaje(acumulado, total),
                }
            )
        return salida

    # ── Eventos ──────────────────────────────────────────────────────────────────────────
    def eventos(self, estado: str | None = "abierto", limite: int = 200) -> list[dict[str, Any]]:
        sql, args = "SELECT * FROM calidad_eventos", []
        if estado:
            sql += " WHERE estado = ?"
            args.append(estado)
        return [
            dict(f)
            for f in self._bd.execute(
                sql + " ORDER BY CASE severidad WHEN 'alta' THEN 0 WHEN 'media' THEN 1 ELSE 2 END,"
                " id DESC LIMIT ?",
                (*args, limite),
            )
        ]

    def gestionar(
        self, evento_id: int, *, causa_raiz: str, accion_mejora: str, cerrar: bool = True
    ) -> None:
        """Registra la causa raíz y la acción de mejora (actuar del PHVA)."""
        if not causa_raiz.strip() or not accion_mejora.strip():
            raise DatoInvalido("Escriba la causa raíz y la acción de mejora.")
        fila = self._bd.execute(
            "SELECT id FROM calidad_eventos WHERE id = ?", (evento_id,)
        ).fetchone()
        if fila is None:
            raise NoEncontrado("El evento no existe.")
        self._bd.execute(
            "UPDATE calidad_eventos SET causa_raiz = ?, accion_mejora = ?, estado = ?,"
            " cerrado_en = ? WHERE id = ?",
            (
                causa_raiz.strip()[:500],
                accion_mejora.strip()[:500],
                "cerrado" if cerrar else "en_curso",
                self.ctx.ahora_iso() if cerrar else None,
                evento_id,
            ),
        )
        self.ctx.auditar("CALIDAD_GESTION", "calidad", evento_id, {"cerrado": cerrar})

    # ── Informes ─────────────────────────────────────────────────────────────────────────
    def informe_markdown(self, periodo: Periodo | None = None) -> str:
        i = self.indicadores(periodo)
        d, pr, cl, ia = i["documentos"], i["procesal"], i["clientes"], i["ia"]
        lineas = [
            f"# Informe de calidad · {i['periodo']['desde']} a {i['periodo']['hasta']}",
            "",
            "## Documentos",
            f"- Generados: {d['generados']}",
            f"- Verificados al primer intento: {d['verificados_al_primer_intento']}",
            f"- Bloqueados al primer intento: {d['bloqueados_al_primer_intento']}",
            f"- Con versión final radicada: {d['con_version_final']}",
            "- Correcciones del abogado: "
            + (
                ", ".join(
                    f"{k} {v}"
                    for k, v in sorted(d["correcciones_del_abogado"].items(), key=lambda x: -x[1])
                )
                or "ninguna"
            ),
            "- Riesgo de la contraparte: "
            + (
                ", ".join(f"{k} {v}" for k, v in d["riesgo_contraparte"].items())
                or "sin revisiones"
            ),
            "",
            "## Procesal",
            f"- Términos vencidos sin cumplir: {pr['terminos_vencidos_sin_cumplir']}",
            f"- Actuaciones sin confirmar (más de 2 días): "
            f"{pr['actuaciones_sin_confirmar_mas_de_2_dias']}",
            f"- Fuentes de vigilancia en pausa: {pr['fuentes_de_vigilancia_en_pausa']}",
            "",
            "## Clientes",
            f"- Contactos: {cl['contactos']} · calificación promedio: "
            f"{cl['calificacion_promedio'] or '—'} · respuesta promedio: "
            f"{cl['horas_respuesta_promedio'] or '—'} h",
            f"- Fallas reportadas: {cl['fallas_reportadas']} · compromisos vencidos: "
            f"{cl['compromisos_vencidos']}",
            f"- Clientes al día en su contacto: {cl['al_dia_en_contacto']}",
            "",
            "## Extracción",
            f"- Relatos: {i['extraccion']['relatos']} · datos propuestos: "
            f"{i['extraccion']['datos_propuestos']} · descartados por falta de respaldo: "
            f"{i['extraccion']['datos_descartados']} "
            f"({i['extraccion']['descartados_sobre_total']})",
            "",
            "## Días promedio por etapa",
            "",
            "| Proceso | Etapa | Casos | Días promedio |",
            "|---|---|---|---|",
            *[
                f"| {e['proceso']} | {e['etapa']} | {e['casos']} | {e['dias_promedio']} |"
                for e in i["etapas"]
            ],
            "",
            "## Inteligencia artificial",
            f"- Llamadas: {ia['llamadas']} (desde caché: {ia['desde_cache']}) · tokens: "
            f"{ia['tokens']}",
            "",
            "## Pareto de eventos",
            "",
            "| Módulo | Tipo | Eventos | Abiertos | Severidad alta | Acumulado |",
            "|---|---|---|---|---|---|",
        ]
        lineas += [
            f"| {e['modulo']} | {e['tipo']} | {e['eventos']} | {e['abiertos']} | "
            f"{e['altos']} | {e['acumulado']} |"
            for e in i["eventos"]
        ]
        if not i["eventos"]:
            lineas.append("| — | Sin eventos en el periodo | 0 | 0 | 0 | — |")
        return "\n".join(lineas) + "\n"

    def eventos_csv(self, periodo: Periodo | None = None) -> str:
        p = periodo or self.periodo()
        desde, hasta = p.sql
        salida = io.StringIO()
        escritor = csv.writer(salida, delimiter=";")
        columnas = [
            "id",
            "creado_en",
            "modulo",
            "tipo",
            "severidad",
            "estado",
            "caso_id",
            "cliente_id",
            "documento_id",
            "descripcion",
            "causa_raiz",
            "accion_mejora",
            "cerrado_en",
        ]
        escritor.writerow(columnas)
        for f in self._bd.execute(
            f"SELECT {', '.join(columnas)} FROM calidad_eventos WHERE creado_en >= ? AND"
            " creado_en < ? ORDER BY id",
            (desde, hasta),
        ):
            escritor.writerow([f[c] if f[c] is not None else "" for c in columnas])
        return salida.getvalue()
