"""Del caso al borrador blindado en el correo del abogado, en una sola orden.

Secuencia (cada paso es auditable y funciona sin IA, con menos ayuda):
 1. Datos: si faltan datos esenciales, se detiene y devuelve las preguntas (no redacta a
    ciegas), salvo que el abogado fuerce el borrador.
 2. Cálculo: el motor liquida y fija plazos con los datos actuales (idempotente).
 3. Conocimiento: batería de preguntas jurídicas del caso, resueltas con el corpus local
    (o importadas de NotebookLM); solo lo respondido llega al redactor.
 4. Redacción: si el formato tiene secciones `{{ ia.* }}` y hay IA, un modelo redacta SOLO
    esas secciones con citas [F#] comprobadas; el resto lo pone el formato del despacho.
 5. Verificación: datos, cifras, fechas, radicado, género y citas contra el caso y el corpus.
 6. Contraparte: ataque determinista + IA de otro proveedor; cada ataque trae su blindaje.
 7. Evidencia: paquete .zip con huellas, verificación, blindaje y liquidación.
 8. Entrega: correo (o .eml) al abogado responsable con el .docx editable.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from app.gestor.agentes.enrutador import Enrutador, SinIA
from app.gestor.agentes.tareas import ORGANIZAR_Y_REDACTAR
from app.gestor.casos.auto_calculo import CalculoAutomatico
from app.gestor.casos.servicio import ServicioCasos
from app.gestor.conocimiento.corpus import Corpus
from app.gestor.conocimiento.servicio import bloque_fragmentos
from app.gestor.documentos import paquete
from app.gestor.documentos.servicio import ServicioDocumentos
from app.gestor.flujo.envio import EnvioAbogado
from app.gestor.flujo.preguntas import ServicioPreguntas
from app.gestor.nucleo.errores import BastiumError
from app.gestor.nucleo.huella import json_canonico
from app.gestor.verificador.adversarial import ServicioAdversarial

registro = logging.getLogger("app.gestor.flujo")
_CITA_F = re.compile(r"\[F(\d+)\]")


@dataclass
class ResultadoFlujo:
    caso_id: int
    estado: str  # faltan_datos | generado | enviado | preparado | error_envio
    pasos: list[str] = field(default_factory=list)
    preguntas: list[dict[str, str]] = field(default_factory=list)
    documento: dict[str, Any] | None = None
    revision: dict[str, Any] | None = None
    envio: dict[str, Any] | None = None
    paquete: str | None = None

    def como_dict(self) -> dict[str, Any]:
        documento = None
        if self.documento:
            documento = {
                k: str(v) if k == "ruta" else v
                for k, v in self.documento.items()
                if k in {"id", "ruta", "huella", "version", "estado", "titulo"}
            }
        envio = (
            None
            if self.envio is None
            else self.envio | {"eml": str(self.envio["eml"]) if self.envio.get("eml") else None}
        )
        return {
            "caso_id": self.caso_id,
            "estado": self.estado,
            "pasos": self.pasos,
            "preguntas": self.preguntas,
            "documento": documento,
            "revision": self.revision,
            "envio": envio,
            "paquete": self.paquete,
        }


class Orquestador:
    def __init__(
        self,
        casos: ServicioCasos,
        documentos: ServicioDocumentos,
        preguntas: ServicioPreguntas,
        adversarial: ServicioAdversarial,
        envio: EnvioAbogado,
        auto: CalculoAutomatico,
        enrutador: Enrutador | None = None,
        corpus: Corpus | None = None,
    ) -> None:
        self.casos = casos
        self.documentos = documentos
        self.preguntas = preguntas
        self.adversarial = adversarial
        self.envio = envio
        self.auto = auto
        self.enrutador = enrutador
        self.corpus = corpus
        self.ctx = casos.ctx

    def producir_y_enviar_borrador(
        self,
        caso_id: int,
        clave: str,
        *,
        extras: dict[str, Any] | None = None,
        forzar: bool = False,
        enviar: bool = True,
        convertir_pdf: bool = True,
    ) -> ResultadoFlujo:
        resultado = ResultadoFlujo(caso_id, "generado")
        plantilla = self.documentos.registro.obtener(clave)
        completitud = self.casos.completitud(caso_id)
        if not completitud.completo and not forzar:
            resultado.estado = "faltan_datos"
            resultado.preguntas = [
                {"clave": p.clave, "pregunta": p.texto} for p in completitud.preguntas
            ]
            resultado.pasos.append(
                f"Faltan {len(completitud.preguntas)} datos: se piden antes de redactar."
            )
            return resultado
        calculo = self.auto.ejecutar(caso_id)
        resultado.pasos.append(
            "Cálculo: "
            + (
                "liquidación nueva"
                if calculo.liquidacion_nueva
                else "liquidación vigente"
                if calculo.liquidacion_id
                else calculo.aviso or "sin liquidación para este proceso"
            )
        )
        self.preguntas.preparar(caso_id, plantilla.tipo, plantilla.titulo)
        resuelto = self.preguntas.resolver(caso_id)
        conocimiento = self.preguntas.para_redactar(caso_id)
        resultado.pasos.append(
            f"Conocimiento: {len(conocimiento)} respuestas con fuente; "
            f"{resuelto['abiertas']} preguntas abiertas."
        )
        secciones, redactor, faltantes = self._redactar(
            caso_id, plantilla.secciones_ia, conocimiento
        )
        if plantilla.secciones_ia:
            resultado.pasos.append(
                f"Redacción: {len(secciones)}/{len(plantilla.secciones_ia)} secciones"
                + (f" ({redactor})" if redactor else " (sin IA: quedan pendientes)")
            )
        generado = self.documentos.generar(
            caso_id,
            clave,
            extras,
            forzar=True,
            secciones=secciones,
            conocimiento=conocimiento,
            redactor=redactor,
            armar_paquete=False,
        )
        if faltantes:
            self._anotar_faltantes(generado, faltantes)
        documento = generado | {"titulo": plantilla.titulo}
        resultado.documento = documento
        resultado.pasos.append(f"Verificación: {generado['estado'].replace('_', ' ')}.")
        caso = self.casos.obtener(caso_id)
        revision = self.adversarial.revisar(
            generado["id"],
            caso,
            generado["texto"],
            generado["informe"],
            plantilla.tipo,
            redactor=redactor,
            paquete_caso=self.casos.paquete_para_conocimiento(caso_id),
        )
        resultado.revision = revision
        resultado.pasos.append(f"Contraparte: {revision['resumen']}")
        ruta_paquete = paquete.armar(
            generado["ruta"],
            generado["informe"],
            self.casos.ultima_liquidacion(caso_id),
            [revision],
            convertir_pdf=convertir_pdf,
        )
        resultado.paquete = str(ruta_paquete)
        resultado.pasos.append("Evidencia: paquete con huellas listo.")
        if enviar:
            envio = self.envio.enviar(caso, documento, revision)
            resultado.envio = envio
            resultado.estado = {"enviado": "enviado", "preparado": "preparado"}.get(
                envio["estado"], "error_envio"
            )
            resultado.pasos.append(f"Entrega: {envio['detalle'] or envio['estado']}.")
        self.ctx.auditar(
            "FLUJO_BORRADOR",
            "caso",
            caso_id,
            {
                "plantilla": clave,
                "estado": resultado.estado,
                "documento": generado["id"],
                "riesgo": revision["riesgo"],
            },
        )
        return resultado

    def _anotar_faltantes(self, generado: dict[str, Any], faltantes: list[str]) -> None:
        """Lo que el redactor no pudo resolver entra al informe (y al estado) del documento."""
        informe = generado["informe"]
        for pendiente in faltantes:
            informe["hallazgos"].append(
                {
                    "nivel": "advertencia",
                    "control": "redaccion_pendiente",
                    "mensaje": f"Redacción: {pendiente}",
                    "fragmento": "",
                }
            )
        if generado["estado"] == "verificado":
            generado["estado"] = informe["estado"] = "con_observaciones"
        self.ctx.conexion.execute(
            "UPDATE documentos SET estado = ?, informe_json = ? WHERE id = ?",
            (generado["estado"], json_canonico(informe), generado["id"]),
        )

    def _redactar(
        self, caso_id: int, secciones: tuple[str, ...], conocimiento: list[dict[str, Any]]
    ) -> tuple[dict[str, str], str | None, list[str]]:
        """Redacta las secciones `ia.*` con fragmentos reales. Sin IA, no inventa nada."""
        if not secciones or self.enrutador is None or self.corpus is None:
            return {}, None, []
        paquete_caso = self.casos.paquete_para_conocimiento(caso_id)
        consulta = " ".join(
            [
                paquete_caso["proceso"]["nombre"],
                *paquete_caso["hechos"][:5],
                *(c["pregunta"] for c in conocimiento[:5]),
            ]
        )
        fragmentos = self.corpus.buscar(
            consulta, paquete_caso["proceso"]["area"], 8
        ) or self.corpus.buscar(consulta, None, 8)
        entrada = (
            f"SECCIONES A REDACTAR: {', '.join(secciones)}\n\n"
            f"EXPEDIENTE EXACTO:\n{json_canonico(paquete_caso)}\n\n"
            f"RESPUESTAS DEL GESTOR DE CONOCIMIENTO:\n{json_canonico(conocimiento)}\n\n"
            f"FRAGMENTOS:\n{bloque_fragmentos(fragmentos) or 'Ninguno en el corpus.'}"
        )
        nombres = tuple(p["nombre"] for p in paquete_caso["partes"])
        try:
            datos, r = self.enrutador.ejecutar_json(
                ORGANIZAR_Y_REDACTAR, entrada, _validar, caso_id=caso_id, nombres=nombres
            )
        except (SinIA, BastiumError) as exc:
            registro.info("Redacción asistida no disponible: %s", exc)
            return {}, None, []
        validos = {f.id for f in fragmentos}
        referencia = {f.id: f"({_fuente_legible(f.titulo, f.ubicacion)})" for f in fragmentos}
        textos: dict[str, str] = {}
        faltantes = [str(p) for p in datos.get("pendientes", [])][:20]
        for nombre in secciones:
            texto = str(datos["secciones"].get(nombre) or "").strip()
            if not texto:
                continue
            invalidas = sorted({f"F{n}" for n in _CITA_F.findall(texto) if int(n) not in validos})
            if invalidas:
                faltantes.append(
                    f"Sección «{nombre}» descartada: citó {', '.join(invalidas)} "
                    "que no están entre los fragmentos."
                )
                continue
            # En el escrito la cita va con su fuente legible, no con el identificador interno.
            textos[nombre] = _CITA_F.sub(lambda m: referencia[int(m.group(1))], texto)
        return textos, r.proveedor, faltantes


def _fuente_legible(titulo: str, ubicacion: str) -> str:
    """«Código Civil (extracto)», «ART-1617» → «Código Civil, art. 1617»."""
    nombre = re.sub(r"\s*\([^)]*\)", "", titulo).strip()
    lugar = re.sub(r"^ART-(\w+)$", r"art. \1", ubicacion)
    return f"{nombre}, {lugar}"


def _validar(datos: Any) -> dict[str, Any]:
    if not isinstance(datos, dict) or not isinstance(datos.get("secciones"), dict):
        raise ValueError('Se esperaba {"secciones": {...}}.')
    if not isinstance(datos.get("pendientes", []), list):
        raise ValueError("«pendientes» debe ser lista.")
    return datos
