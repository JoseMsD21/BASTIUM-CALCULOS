"""Consultas al conocimiento: recuperar fragmentos reales y, si hay IA, sintetizar con citas
obligatorias que se comprueban contra lo recuperado (puerta G4: ninguna cita inventada).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.gestor.agentes.base import Nivel
from app.gestor.agentes.enrutador import Enrutador, SinIA
from app.gestor.agentes.tareas import ANALIZAR_ACTUACION, RESPONDER_CONSULTA, Tarea
from app.gestor.conocimiento.corpus import Corpus, Fragmento
from app.gestor.nucleo.huella import json_canonico

_CITA_F = re.compile(r"\bF(\d+)\b")
PALABRAS_COMPLEJAS = (
    "estrategia",
    "jurisprudencia",
    "contradic",
    "inconstitucional",
    "precedente",
    "unificación",
    "nulidad",
    "excepción",
)


@dataclass
class RespuestaConocimiento:
    texto: str
    fragmentos: list[Fragmento]
    citas_invalidas: list[str] = field(default_factory=list)
    modelo: str | None = None

    @property
    def fundada(self) -> bool:
        return not self.citas_invalidas and bool(self.fragmentos)


def bloque_fragmentos(fragmentos: list[Fragmento]) -> str:
    return "\n\n".join(
        f"[{f.etiqueta}] {f.titulo} — {f.ubicacion}\n{f.texto[:1800]}" for f in fragmentos
    )


def nivel_por_complejidad(pregunta: str, fragmentos: list[Fragmento]) -> Nivel:
    """Medio por defecto; alto si la pregunta es estratégica o los fragmentos son muchos."""
    texto = pregunta.lower()
    if any(p in texto for p in PALABRAS_COMPLEJAS) or len(fragmentos) > 8 or len(texto) > 900:
        return Nivel.ALTO
    return Nivel.MEDIO


class ServicioConocimiento:
    def __init__(self, corpus: Corpus, enrutador: Enrutador | None = None) -> None:
        self.corpus = corpus
        self.enrutador = enrutador

    def responder(
        self,
        pregunta: str,
        coleccion: str | None = None,
        caso_id: int | None = None,
        limite: int = 6,
    ) -> RespuestaConocimiento:
        fragmentos = self.corpus.buscar(pregunta, coleccion, limite)
        if not fragmentos:
            return RespuestaConocimiento(
                "No hay fuentes en el corpus que respondan esta consulta. Cargue la norma o "
                "la sentencia en Conocimiento (o consúltela en el cuaderno de NotebookLM).",
                [],
            )
        if self.enrutador is None:
            return RespuestaConocimiento(
                "Fragmentos encontrados (sin síntesis de IA):", fragmentos
            )
        nivel = nivel_por_complejidad(pregunta, fragmentos)
        tarea = Tarea(
            RESPONDER_CONSULTA.nombre,
            nivel,
            RESPONDER_CONSULTA.sistema,
            json=False,
            max_tokens=RESPONDER_CONSULTA.max_tokens,
        )
        entrada = f"FRAGMENTOS:\n{bloque_fragmentos(fragmentos)}\n\nCONSULTA: {pregunta}"
        try:
            r = self.enrutador.ejecutar(tarea, entrada, caso_id=caso_id)
        except SinIA as exc:
            return RespuestaConocimiento(f"Fragmentos encontrados ({exc.mensaje})", fragmentos)
        validos = {f.id for f in fragmentos}
        invalidas = sorted({f"F{n}" for n in _CITA_F.findall(r.texto) if int(n) not in validos})
        return RespuestaConocimiento(r.texto, fragmentos, invalidas, f"{r.proveedor}:{r.modelo}")

    def analizar_actuacion(
        self,
        paquete: dict[str, Any],
        actuacion: dict[str, Any],
        caso_id: int,
        nombres: tuple[str, ...] = (),
    ) -> dict[str, Any] | None:
        """Qué pide el juzgado y qué hacer, con fragmentos del área. None si no hay IA."""
        if self.enrutador is None:
            return None
        consulta = f"{actuacion.get('descripcion', '')} {actuacion.get('anotacion', '')}"
        coleccion = paquete["proceso"]["area"]  # colecciones = códigos de área del catálogo
        fragmentos = self.corpus.buscar(consulta, coleccion, 6) or self.corpus.buscar(consulta)
        entrada = (
            f"EXPEDIENTE (resumen exacto de Bastium):\n{json_canonico(paquete)}\n\n"
            f"ACTUACIÓN NUEVA:\n{json_canonico(actuacion)}\n\n"
            f"FRAGMENTOS:\n{bloque_fragmentos(fragmentos) or 'Ninguno en el corpus.'}"
        )
        try:
            analisis, r = self.enrutador.ejecutar_json(
                ANALIZAR_ACTUACION, entrada, _validar_analisis, caso_id=caso_id, nombres=nombres
            )
        except SinIA:
            return None
        validos = {f.etiqueta for f in fragmentos}
        analisis["citas_invalidas"] = [c for c in analisis.get("citas", []) if c not in validos]
        analisis["fragmentos"] = [
            {"id": f.etiqueta, "titulo": f.titulo, "ubicacion": f.ubicacion} for f in fragmentos
        ]
        analisis["modelo"] = f"{r.proveedor}:{r.modelo}"
        return analisis


def _validar_analisis(datos: Any) -> dict[str, Any]:
    if not isinstance(datos, dict) or not isinstance(datos.get("que_pide"), str):
        raise ValueError("Falta «que_pide».")
    if not isinstance(datos.get("pasos", []), list):
        raise ValueError("«pasos» debe ser lista.")
    datos.setdefault("pasos", [])
    datos.setdefault("riesgos", [])
    datos.setdefault("citas", [])
    datos.setdefault("documento_sugerido", "")
    return datos
