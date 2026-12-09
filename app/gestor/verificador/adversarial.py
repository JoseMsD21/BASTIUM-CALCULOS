"""Revisión adversarial: cómo atacaría la contraparte este escrito, y cómo blindarlo.

Dos capas, siempre en este orden:
1. Determinista (cero tokens): reglas sobre el expediente — prescripción o caducidad vencida,
   falta de poder o de título ejecutivo entre los anexos, demandado sin datos de notificación,
   liquidación desactualizada o sin los abonos registrados, inmediatez de la tutela,
   requisitos legales incumplidos y hallazgos del verificador.
2. IA (opcional): un modelo DISTINTO del que redactó actúa como apoderado contrario. Solo se
   conservan los ataques que citan texto literal del escrito (o que son generales) y nunca
   bajan el riesgo calculado por las reglas.
El resultado queda en `revisiones_adversariales` y viaja en el paquete de evidencia.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

from app.gestor.agentes.enrutador import Enrutador, SinIA
from app.gestor.agentes.tareas import ATAQUE_CONTRAPARTE
from app.gestor.nucleo.huella import json_canonico
from app.gestor.nucleo.texto import normalizar
from app.gestor.plataforma.contexto import Contexto

GRAVEDADES = ("baja", "media", "alta", "critica")
DIAS_LIQUIDACION_VIGENTE = 30
MESES_INMEDIATEZ = 6


@dataclass(frozen=True)
class Ataque:
    tipo: str
    gravedad: str
    ataque: str
    blindaje: str
    norma: str = ""
    texto_documento: str = ""
    origen: str = "determinista"


@dataclass
class RevisionAdversarial:
    ataques: list[Ataque] = field(default_factory=list)
    modelo: str | None = None

    @property
    def riesgo(self) -> str:
        if not self.ataques:
            return "bajo"
        nivel = max(GRAVEDADES.index(a.gravedad) for a in self.ataques)
        return ("bajo", "medio", "alto", "critico")[nivel]

    def resumen(self) -> str:
        if not self.ataques:
            return "Sin ataques relevantes identificados."
        conteo = {g: sum(1 for a in self.ataques if a.gravedad == g) for g in GRAVEDADES}
        partes = [f"{n} {g}" for g, n in reversed(conteo.items()) if n]
        return f"Riesgo {self.riesgo}: {', '.join(partes)}."

    def como_dict(self) -> dict[str, Any]:
        return {
            "riesgo": self.riesgo,
            "resumen": self.resumen(),
            "modelo": self.modelo,
            "ataques": [asdict(a) for a in self.ataques],
        }


def revisar_determinista(
    caso: dict[str, Any], informe: dict[str, Any], tipo_escrito: str, hoy: date
) -> RevisionAdversarial:
    """`caso` es el diccionario de `ServicioCasos.obtener`; `informe`, el del verificador."""
    r = RevisionAdversarial()
    agregar = r.ataques.append
    datos = caso["caso"]["datos"]
    proceso = caso["proceso"]
    categorias = {a["categoria"] for a in caso.get("anexos", [])}
    inicia_proceso = tipo_escrito in {"demanda", "tutela"}

    for t in caso["terminos"]:
        texto = normalizar(t["descripcion"])
        if (
            t["estado"] == "abierto"
            and t["actuacion_id"] is None
            and t["semaforo"] == "vencido"
            and ("prescrip" in texto or "caducidad" in texto)
        ):
            figura = "caducidad" if "caducidad" in texto else "prescripción"
            agregar(
                Ataque(
                    "merito",
                    "critica",
                    f"Excepción de {figura}: «{t['descripcion']}» venció el {t['vencimiento']}.",
                    "Verifique causales de interrupción o suspensión (p. ej. "
                    "reconocimiento de la deuda, demanda anterior) y pruébelas, o "
                    "reformule la pretensión.",
                    t["norma"],
                )
            )
    if inicia_proceso and caso["caso"]["rol_cliente"] in {"demandante", "accionante"}:
        if "poder" not in categorias and tipo_escrito == "demanda":
            agregar(
                Ataque(
                    "procesal",
                    "alta",
                    "Excepción previa de indebida representación o inadmisión: no hay "
                    "poder entre los anexos.",
                    "Suba el poder especial (con presentación personal o por mensaje de "
                    "datos según Ley 2213 de 2022, art. 5).",
                    "CGP art. 74 y 84 num. 1",
                )
            )
        if (
            proceso.modulo_calculo in {"alimentos", "mora_civil", "mora_comercial"}
            and "titulo_ejecutivo" not in categorias
            and tipo_escrito == "demanda"
        ):
            agregar(
                Ataque(
                    "probatorio",
                    "critica",
                    "Sin título ejecutivo en los anexos el juez niega el mandamiento de pago.",
                    "Suba la copia del título (acta, sentencia, pagaré) y relaciónelo como anexo.",
                    "CGP art. 422 y 430",
                )
            )
        demandado = next(
            (p for p in caso["partes"] if p["rol"] in {"demandado", "accionado"}), None
        )
        if demandado is not None:
            if not (demandado.get("direccion") or demandado.get("correo")):
                agregar(
                    Ataque(
                        "procesal",
                        "alta",
                        f"Sin dirección física ni electrónica de {demandado['nombre']}: "
                        "la demanda se inadmite o la notificación se anula.",
                        "Registre la dirección o el correo y la forma como se obtuvo "
                        "(Ley 2213 de 2022, art. 8).",
                        "CGP art. 82 num. 10",
                    )
                )
            if demandado.get("tipo_persona") == "natural" and not demandado.get(
                "documento_numero"
            ):
                agregar(
                    Ataque(
                        "forma",
                        "media",
                        f"No hay número de documento de {demandado['nombre']}: riesgo de "
                        "indebida identificación de la parte.",
                        "Complete el documento o explique por qué se desconoce.",
                        "CGP art. 82 num. 2",
                    )
                )
    liquidaciones = caso.get("liquidaciones") or []
    if liquidaciones and proceso.modulo_calculo != "ninguno":
        ultima = liquidaciones[0]
        dias = (hoy - date.fromisoformat(ultima["creado_en"][:10])).days
        if dias > DIAS_LIQUIDACION_VIGENTE:
            agregar(
                Ataque(
                    "dato",
                    "media",
                    f"La liquidación tiene {dias} días: la contraparte objetará el corte.",
                    "Reliquide al día de radicación (el motor lo hace en segundos).",
                    "CGP art. 446",
                )
            )
        abonos_despues = [
            a for a in caso.get("abonos", []) if a["creado_en"] > ultima["creado_en"]
        ]
        if abonos_despues:
            agregar(
                Ataque(
                    "dato",
                    "alta",
                    "Hay abonos registrados después de la última liquidación: la cifra "
                    "cobrada excede lo debido (posible cobro de lo no debido).",
                    "Reliquide para imputar los abonos.",
                    "C.C. art. 1653",
                )
            )
    if tipo_escrito == "tutela" and datos.get("fecha_vulneracion"):
        vulneracion = date.fromisoformat(datos["fecha_vulneracion"])
        meses = (hoy.year - vulneracion.year) * 12 + hoy.month - vulneracion.month
        if meses > MESES_INMEDIATEZ:
            agregar(
                Ataque(
                    "procesal",
                    "alta",
                    f"Improcedencia por falta de inmediatez: han pasado {meses} meses "
                    "desde la vulneración.",
                    "Explique por qué la vulneración es actual o continuada, o la causa "
                    "justificada de la demora (jurisprudencia de la Corte Constitucional "
                    "sobre inmediatez).",
                    "Decreto 2591 de 1991",
                )
            )
    for h in informe.get("hallazgos", []):
        if h["nivel"] in {"bloqueante", "advertencia"} and h["control"] not in {"seccion_ia"}:
            agregar(
                Ataque(
                    "forma" if h["control"].startswith("requisito") else "dato",
                    "alta" if h["nivel"] == "bloqueante" else "media",
                    f"La contraparte aprovechará: {h['mensaje']}",
                    "Corrija el dato en el caso y regenere el documento.",
                    "",
                    h.get("fragmento", ""),
                )
            )
    return r


class ServicioAdversarial:
    def __init__(self, ctx: Contexto, enrutador: Enrutador | None = None) -> None:
        self.ctx = ctx
        self.enrutador = enrutador

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    def revisar(
        self,
        documento_id: int,
        caso: dict[str, Any],
        texto: str,
        informe: dict[str, Any],
        tipo_escrito: str,
        *,
        redactor: str | None = None,
        paquete_caso: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        revision = revisar_determinista(caso, informe, tipo_escrito, self.ctx.reloj.hoy())
        self._guardar(documento_id, caso["caso"]["id"], "determinista", None, revision)
        if self.enrutador is not None:
            ia = self._ataque_ia(caso, texto, redactor, paquete_caso)
            if ia is not None:
                self._guardar(documento_id, caso["caso"]["id"], "ia", ia.modelo, ia)
                revision.ataques.extend(ia.ataques)
                revision.modelo = ia.modelo
        if revision.riesgo in {"alto", "critico"}:
            self.ctx.registrar_calidad(
                "verificador",
                "riesgo_adversarial",
                revision.resumen(),
                severidad="alta",
                caso_id=caso["caso"]["id"],
                documento_id=documento_id,
            )
        return revision.como_dict()

    def _ataque_ia(
        self,
        caso: dict[str, Any],
        texto: str,
        redactor: str | None,
        paquete_caso: dict[str, Any] | None,
    ) -> RevisionAdversarial | None:
        if self.enrutador is None:
            return None
        expediente = paquete_caso or {
            "proceso": caso["proceso"].nombre,
            "hechos": [h["texto"] for h in caso["hechos"]],
        }
        entrada = (
            f"EXPEDIENTE EXACTO (Bastium):\n{json_canonico(expediente)}\n\n"
            f"ESCRITO A ATACAR:\n{texto[:24000]}"
        )
        nombres = tuple(p["nombre"] for p in caso["partes"])
        try:
            datos, r = self.enrutador.ejecutar_json(
                ATAQUE_CONTRAPARTE,
                entrada,
                _validar,
                caso_id=caso["caso"]["id"],
                nombres=nombres,
                verificador=True,
                excluir_proveedor=redactor,
            )
        except SinIA:
            return None
        texto_n = normalizar(texto)
        revision = RevisionAdversarial(modelo=f"{r.proveedor}:{r.modelo}")
        for a in datos["ataques"]:
            citado = str(a.get("texto_documento") or "")
            if citado and normalizar(citado) not in texto_n:
                continue  # el modelo atacó una frase que no está en el escrito
            gravedad = a.get("gravedad") if a.get("gravedad") in GRAVEDADES else "media"
            revision.ataques.append(
                Ataque(
                    str(a.get("tipo") or "merito")[:20],
                    gravedad,
                    str(a.get("ataque", ""))[:800],
                    str(a.get("blindaje", ""))[:800],
                    str(a.get("norma") or "")[:200],
                    citado[:300],
                    "ia",
                )
            )
        return revision

    def _guardar(
        self,
        documento_id: int,
        caso_id: int,
        origen: str,
        modelo: str | None,
        revision: RevisionAdversarial,
    ) -> None:
        self._bd.execute(
            "INSERT INTO revisiones_adversariales (documento_id, caso_id, origen, modelo, riesgo,"
            " ataques_json, resumen, creado_en) VALUES (?,?,?,?,?,?,?,?)",
            (
                documento_id,
                caso_id,
                origen,
                modelo,
                revision.riesgo,
                json_canonico([asdict(a) for a in revision.ataques]),
                revision.resumen(),
                self.ctx.ahora_iso(),
            ),
        )

    def ultima(self, documento_id: int) -> dict[str, Any] | None:
        """La última revisión completa: su capa determinista y la IA que la siguió."""
        filas = self._bd.execute(
            "SELECT * FROM revisiones_adversariales WHERE documento_id = ? ORDER BY id",
            (documento_id,),
        ).fetchall()
        base = max((f["id"] for f in filas if f["origen"] == "determinista"), default=None)
        if base is None:
            return None
        ataques: list[dict[str, Any]] = []
        modelo = None
        for f in filas:
            if f["id"] >= base:
                ataques += json.loads(f["ataques_json"])
                modelo = f["modelo"] or modelo
        return RevisionAdversarial([Ataque(**a) for a in ataques], modelo).como_dict()


def _validar(datos: Any) -> dict[str, Any]:
    if not isinstance(datos, dict) or not isinstance(datos.get("ataques"), list):
        raise ValueError('Se esperaba {"ataques": [...]}.')
    return datos
