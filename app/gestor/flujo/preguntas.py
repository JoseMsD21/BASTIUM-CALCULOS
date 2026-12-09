"""Preguntas jurídicas del caso: lo que el abogado debe tener resuelto ANTES de redactar.

Flujo:
1. `preparar` arma la batería según el proceso, el tipo de escrito y el estado del caso
   (competencia, procedencia, requisitos, prescripción, pruebas, excepciones previsibles…).
2. `resolver` responde cada pregunta con el corpus local (y la IA, si hay), con citas que se
   comprueban contra lo recuperado. Sin fuentes suficientes la pregunta queda abierta.
3. Para NotebookLM: `exportar` produce la consulta seudonimizada lista para pegar y
   `importar` registra lo que respondió el cuaderno (cada cita se contrasta con el corpus).
4. El abogado marca «verificada» lo que revisó; solo lo respondido o verificado pasa al
   redactor como conocimiento del caso.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.gestor.casos.servicio import ServicioCasos
from app.gestor.conocimiento import cuadernos
from app.gestor.conocimiento.servicio import ServicioConocimiento
from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado
from app.gestor.nucleo.huella import json_canonico
from app.gestor.plataforma.bd import transaccion
from app.gestor.plataforma.contexto import Contexto

ESTADOS = ("abierta", "respondida", "verificada", "descartada")


@dataclass(frozen=True)
class PreguntaBase:
    clave: str
    categoria: str
    texto: str


# Batería común: lo que todo escrito que abre o impulsa un proceso debe resolver.
COMUNES = (
    PreguntaBase(
        "competencia",
        "procesal",
        "¿Qué juez es competente (factor objetivo, territorial y cuantía) para este "
        "{proceso} y en qué norma se funda?",
    ),
    PreguntaBase(
        "legitimacion",
        "sustancial",
        "¿Están legitimadas por activa y por pasiva las partes del caso? ¿Qué prueba "
        "de la calidad se debe aportar?",
    ),
    PreguntaBase(
        "requisitos_formales",
        "procesal",
        "¿Qué requisitos formales exige la ley para el escrito «{escrito}» en un "
        "{proceso} (CGP arts. 82, 84 y Ley 2213 de 2022, o la norma especial)?",
    ),
    PreguntaBase(
        "pruebas",
        "probatoria",
        "¿Qué pruebas documentales y de otro tipo sustentan cada hecho y cuáles faltan "
        "en el expediente?",
    ),
    PreguntaBase(
        "excepciones_previsibles",
        "estrategia",
        "¿Qué excepciones previas y de mérito propondría la contraparte y cómo se "
        "anticipan en el escrito?",
    ),
)
POR_MODULO = {
    "alimentos": (
        PreguntaBase(
            "titulo_ejecutivo",
            "sustancial",
            "¿El acta o la sentencia que fijó la cuota presta mérito ejecutivo (CGP art. "
            "422) y qué requisitos debe cumplir la copia que se aporta?",
        ),
        PreguntaBase(
            "prescripcion_cuotas",
            "sustancial",
            "¿Qué cuotas alimentarias podrían estar prescritas y desde cuándo se cuenta "
            "la prescripción de cada cuota?",
        ),
        PreguntaBase(
            "medidas_cautelares",
            "procesal",
            "¿Qué medidas cautelares proceden (embargo de salario, impedimento de salida "
            "del país, reporte en deudores alimentarios) y con qué límites?",
        ),
    ),
    "mora_civil": (
        PreguntaBase(
            "titulo_ejecutivo",
            "sustancial",
            "¿El documento contiene una obligación clara, expresa y exigible (CGP art. 422)?",
        ),
        PreguntaBase(
            "intereses_aplicables",
            "sustancial",
            "¿Qué interés corresponde (legal civil del 6 % anual, art. 1617 C.C., o el "
            "pactado) y desde cuándo se causa?",
        ),
    ),
}
POR_TIPO_ESCRITO = {
    "tutela": (
        PreguntaBase(
            "procedencia_tutela",
            "procesal",
            "¿Se cumplen subsidiariedad e inmediatez para esta tutela (Decreto 2591 de "
            "1991) y qué precedente de la Corte Constitucional lo respalda?",
        ),
        PreguntaBase(
            "derecho_fundamental",
            "sustancial",
            "¿Qué derecho fundamental se vulnera y cuál es la orden concreta que debe "
            "pedirse al juez?",
        ),
    ),
    "peticion": (
        PreguntaBase(
            "destinatario_peticion",
            "procesal",
            "¿Quién es la autoridad o particular obligado a responder y qué término "
            "tiene según la Ley 1755 de 2015?",
        ),
    ),
    "liquidacion": (
        PreguntaBase(
            "oportunidad_liquidacion",
            "procesal",
            "¿En qué oportunidad procesal se presenta la liquidación del crédito (CGP "
            "art. 446) y qué debe contener?",
        ),
    ),
}


class ServicioPreguntas:
    def __init__(
        self, ctx: Contexto, casos: ServicioCasos, conocimiento: ServicioConocimiento | None = None
    ) -> None:
        self.ctx = ctx
        self.casos = casos
        self.conocimiento = conocimiento

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    def preparar(
        self, caso_id: int, tipo_escrito: str = "demanda", escrito: str = ""
    ) -> list[dict[str, Any]]:
        """Crea las preguntas que falten (idempotente) y devuelve la batería del caso."""
        proceso = self.casos.proceso_de(caso_id)
        bateria = [
            *COMUNES,
            *POR_MODULO.get(proceso.modulo_calculo, ()),
            *POR_TIPO_ESCRITO.get(tipo_escrito, ()),
        ]
        if any(p.desde_campo for p in proceso.plazos_sustantivos):
            bateria.append(
                PreguntaBase(
                    "prescripcion_caducidad",
                    "sustancial",
                    "¿Está vigente la acción o hay prescripción o caducidad? "
                    "(Bastium ya calculó el "
                    "plazo: confirme la norma y las causales de interrupción o suspensión).",
                )
            )
        with transaccion(self._bd):
            for p in bateria:
                texto = p.texto.format(
                    proceso=proceso.nombre.lower(), escrito=escrito or tipo_escrito
                )
                self._bd.execute(
                    "INSERT OR IGNORE INTO preguntas_caso (caso_id, clave, categoria, pregunta,"
                    " actualizado_en) VALUES (?,?,?,?,?)",
                    (caso_id, p.clave, p.categoria, texto, self.ctx.ahora_iso()),
                )
        return self.listar(caso_id)

    def listar(self, caso_id: int) -> list[dict[str, Any]]:
        return [
            dict(f) | {"citas": json.loads(f["citas_json"])}
            for f in self._bd.execute(
                "SELECT * FROM preguntas_caso WHERE caso_id = ? ORDER BY id", (caso_id,)
            )
        ]

    def _fila(self, pregunta_id: int) -> sqlite3.Row:
        fila = self._bd.execute(
            "SELECT * FROM preguntas_caso WHERE id = ?", (pregunta_id,)
        ).fetchone()
        if fila is None:
            raise NoEncontrado("La pregunta no existe.")
        return fila

    def responder_manual(self, pregunta_id: int, respuesta: str, fuente: str = "abogado") -> None:
        if not respuesta.strip():
            raise DatoInvalido("La respuesta está vacía.")
        fila = self._fila(pregunta_id)
        estado = "verificada" if fuente == "abogado" else "respondida"
        self._guardar(fila["id"], respuesta.strip(), fuente, [], estado)
        self.ctx.auditar(
            "PREGUNTA_RESPONDIDA",
            "caso",
            fila["caso_id"],
            {"clave": fila["clave"], "fuente": fuente},
        )

    def marcar(self, pregunta_id: int, estado: str) -> None:
        if estado not in ESTADOS:
            raise DatoInvalido(f"Estado: {', '.join(ESTADOS)}.")
        fila = self._fila(pregunta_id)
        if estado == "verificada" and not fila["respuesta"]:
            raise DatoInvalido("No se puede verificar una pregunta sin respuesta.")
        self._bd.execute(
            "UPDATE preguntas_caso SET estado = ?, actualizado_en = ? WHERE id = ?",
            (estado, self.ctx.ahora_iso(), pregunta_id),
        )
        self.ctx.auditar(
            "PREGUNTA_" + estado.upper(), "caso", fila["caso_id"], {"clave": fila["clave"]}
        )

    def _guardar(
        self,
        pregunta_id: int,
        respuesta: str,
        fuente: str,
        citas: list[dict[str, Any]],
        estado: str,
    ) -> None:
        self._bd.execute(
            "UPDATE preguntas_caso SET respuesta = ?, fuente = ?, citas_json = ?, estado = ?,"
            " actualizado_en = ? WHERE id = ?",
            (respuesta, fuente, json_canonico(citas), estado, self.ctx.ahora_iso(), pregunta_id),
        )

    def resolver(self, caso_id: int) -> dict[str, int]:
        """Responde con el corpus (y la IA si hay) las preguntas abiertas del caso."""
        resumen = {"respondidas": 0, "abiertas": 0}
        if self.conocimiento is None:
            resumen["abiertas"] = sum(1 for p in self.listar(caso_id) if p["estado"] == "abierta")
            return resumen
        paquete = self.casos.paquete_para_conocimiento(caso_id)
        area = paquete["proceso"]["area"]
        contexto = (
            f"Proceso: {paquete['proceso']['nombre']}. Etapa: {paquete['etapa']}. "
            f"Cliente: {paquete['rol_cliente']}."
        )
        for p in self.listar(caso_id):
            if p["estado"] != "abierta":
                continue
            r = self.conocimiento.responder(f"{contexto}\n{p['pregunta']}", area, caso_id)
            if not r.fragmentos:
                r = self.conocimiento.responder(p["pregunta"], None, caso_id)
            if not r.fragmentos or r.citas_invalidas:
                resumen["abiertas"] += 1
                continue
            citas = [
                {"id": f.etiqueta, "titulo": f.titulo, "ubicacion": f.ubicacion}
                for f in r.fragmentos
            ]
            texto = (
                r.texto
                if r.modelo
                else "Fuentes pertinentes: "
                + "; ".join(f"{f.titulo} ({f.ubicacion})" for f in r.fragmentos)
            )
            self._guardar(p["id"], texto, r.modelo or "corpus", citas, "respondida")
            resumen["respondidas"] += 1
        return resumen

    # ── NotebookLM (ida y vuelta, sin API) ───────────────────────────────────────────────
    def exportar(self, caso_id: int, destino: Path) -> Path:
        """Archivo .md con las preguntas abiertas, seudonimizado y listo para pegar."""
        paquete = self.casos.paquete_para_conocimiento(caso_id)
        abiertas = [p for p in self.listar(caso_id) if p["estado"] == "abierta"]
        if not abiertas:
            raise DatoInvalido("No hay preguntas abiertas para exportar.")
        bloque = "\n".join(f"### [{p['clave']}] {p['pregunta']}" for p in abiertas)
        consulta = cuadernos.preparar_pregunta(
            paquete,
            (
                "Responda cada pregunta en su propia sección, iniciando con el mismo encabezado "
                "### [clave] y citando norma y artículo exactos.\n\n" + bloque
            ),
        )
        codigo = self.casos.obtener(caso_id)["caso"]["codigo"]
        destino.mkdir(parents=True, exist_ok=True)
        ruta = destino / f"{codigo}-preguntas.md"
        ruta.write_text(
            cuadernos.INSTRUCCIONES_CUADERNO + "\n---\n\n" + consulta + "\n", encoding="utf-8"
        )
        return ruta

    def importar(self, caso_id: int, texto: str) -> dict[str, int]:
        """Registra la respuesta del cuaderno: cada sección `### [clave]` responde una
        pregunta. Las citas se contrastan con el corpus; sin respaldo, queda «respondida» con
        advertencia (nunca «verificada» automáticamente)."""
        secciones = dict(
            re.findall(r"###\s*\[([a-z_]+)\][^\n]*\n(.*?)(?=\n###\s*\[|\Z)", texto, flags=re.S)
        )
        if not secciones:
            raise DatoInvalido("No se encontraron secciones «### [clave]» en la respuesta.")
        preguntas = {p["clave"]: p for p in self.listar(caso_id)}
        area = self.casos.proceso_de(caso_id).area
        resumen = {"registradas": 0, "sin_respaldo": 0, "desconocidas": 0}
        for clave, respuesta in secciones.items():
            pregunta = preguntas.get(clave)
            if pregunta is None or not respuesta.strip():
                resumen["desconocidas"] += 1
                continue
            citas: list[dict[str, Any]] = []
            if self.conocimiento is not None:
                r = cuadernos.registrar_respuesta(
                    self.conocimiento.corpus,
                    area,
                    pregunta["pregunta"],
                    respuesta.strip(),
                    caso_id,
                )
                citas = r["citas"]
                resumen["sin_respaldo"] += len(r["sin_respaldo"])
            self._guardar(pregunta["id"], respuesta.strip(), "notebooklm", citas, "respondida")
            resumen["registradas"] += 1
        self.ctx.auditar("PREGUNTAS_IMPORTADAS", "caso", caso_id, resumen)
        return resumen

    def para_redactar(self, caso_id: int) -> list[dict[str, Any]]:
        """Lo que el redactor puede usar: solo respuestas con fuente (respondidas o
        verificadas), con su estado para que el escrito no trate igual lo no revisado."""
        return [
            {
                "clave": p["clave"],
                "pregunta": p["pregunta"],
                "respuesta": p["respuesta"],
                "estado": p["estado"],
                "fuente": p["fuente"],
                "citas": p["citas"],
            }
            for p in self.listar(caso_id)
            if p["estado"] in ("respondida", "verificada")
        ]
