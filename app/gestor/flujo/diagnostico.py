"""Diagnóstico del caso: en qué etapa está, qué falta y qué documento sigue.

Responde, sin IA, las preguntas que el abogado hace al abrir un expediente:
¿en qué etapa va?, ¿qué datos faltan?, ¿qué documentos exige la etapa y cuáles tienen formato
listo?, ¿qué requisitos legales no se cumplen aún?, ¿qué término vence primero?
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from app.gestor.casos.auto_calculo import CalculoAutomatico
from app.gestor.casos.servicio import ServicioCasos
from app.gestor.documentos.servicio import ServicioDocumentos
from app.gestor.nucleo.errores import NoEncontrado


@dataclass
class DocumentoEtapa:
    clave: str
    titulo: str
    formato_listo: bool
    formato_revisado: bool
    generado: str | None  # estado del último generado (borrador, verificado, …)
    requisitos: list[dict[str, str]] = field(default_factory=list)


@dataclass
class Diagnostico:
    caso_id: int
    etapa: str
    etapa_nombre: str
    etapas: list[dict[str, Any]]
    completitud: int
    preguntas: list[dict[str, str]]
    faltan_para_liquidar: list[str]
    documentos: list[DocumentoEtapa]
    termino_mas_proximo: dict[str, Any] | None
    etapa_sugerida: str | None
    siguiente_paso: str

    def como_dict(self) -> dict[str, Any]:
        return asdict(self)


class ServicioDiagnostico:
    def __init__(
        self,
        casos: ServicioCasos,
        documentos: ServicioDocumentos | None = None,
        auto: CalculoAutomatico | None = None,
    ) -> None:
        self.casos = casos
        self.documentos = documentos
        self.auto = auto or CalculoAutomatico(casos)

    def diagnosticar(self, caso_id: int) -> Diagnostico:
        todo = self.casos.obtener(caso_id)
        proceso = todo["proceso"]
        actual = todo["caso"]["etapa"]
        etapa = proceso.etapa(actual)
        claves = [e.clave for e in proceso.etapas]
        posicion = claves.index(actual) if actual in claves else 0
        etapas = [
            {
                "clave": e.clave,
                "nombre": e.nombre,
                "estado": "hecha" if i < posicion else "actual" if i == posicion else "pendiente",
            }
            for i, e in enumerate(proceso.etapas)
        ]
        completitud = todo["completitud"]
        preguntas = [
            {"clave": p.clave, "etiqueta": p.etiqueta, "pregunta": p.texto}
            for p in completitud.preguntas
        ]
        documentos = self._documentos(caso_id, etapa.documentos, todo["documentos"])
        abiertos = [t for t in todo["terminos"] if t["estado"] == "abierto"]
        proximo = min(abiertos, key=lambda t: t["vencimiento"]) if abiertos else None
        faltan_liq = self.auto.faltantes_para_liquidar(caso_id)
        diagnostico = Diagnostico(
            caso_id=caso_id,
            etapa=etapa.clave,
            etapa_nombre=etapa.nombre,
            etapas=etapas,
            completitud=completitud.porcentaje,
            preguntas=preguntas,
            faltan_para_liquidar=faltan_liq,
            documentos=documentos,
            termino_mas_proximo=None
            if proximo is None
            else {
                "descripcion": proximo["descripcion"],
                "vence": proximo["vencimiento"],
                "semaforo": proximo["semaforo"],
                "norma": proximo["norma"],
            },
            etapa_sugerida=self.casos.etapa_sugerida(caso_id),
            siguiente_paso="",
        )
        diagnostico.siguiente_paso = self._siguiente(diagnostico, todo)
        return diagnostico

    def _documentos(
        self, caso_id: int, claves: tuple[str, ...], generados: list[dict[str, Any]]
    ) -> list[DocumentoEtapa]:
        ultimo = {}
        for d in sorted(generados, key=lambda d: d["id"]):
            ultimo[d["plantilla"]] = d["estado"]
        salida = []
        for clave in claves:
            if self.documentos is None:
                salida.append(
                    DocumentoEtapa(
                        clave,
                        clave.replace("_", " ").capitalize(),
                        False,
                        False,
                        ultimo.get(clave),
                    )
                )
                continue
            try:
                plantilla = self.documentos.registro.obtener(clave)
            except NoEncontrado:
                salida.append(
                    DocumentoEtapa(
                        clave,
                        clave.replace("_", " ").capitalize(),
                        False,
                        False,
                        ultimo.get(clave),
                    )
                )
                continue
            requisitos = [
                {"nivel": r.nivel, "mensaje": r.mensaje}
                for r in self.documentos.requisitos(caso_id, clave)
            ]
            salida.append(
                DocumentoEtapa(
                    clave,
                    plantilla.titulo,
                    True,
                    plantilla.revisada,
                    ultimo.get(clave),
                    requisitos,
                )
            )
        return salida

    @staticmethod
    def _siguiente(d: Diagnostico, todo: dict[str, Any]) -> str:
        """Una sola instrucción, la más urgente primero."""
        termino = d.termino_mas_proximo
        if termino and termino["semaforo"] in {"rojo", "vencido"}:
            return f"Atienda ya: «{termino['descripcion']}» vence el {termino['vence']}."
        if d.preguntas:
            return f"Complete el dato: {d.preguntas[0]['pregunta']}"
        if d.faltan_para_liquidar:
            return f"Para liquidar falta: {', '.join(d.faltan_para_liquidar)}."
        if d.etapa_sugerida:
            return f"Las actuaciones indican la etapa «{d.etapa_sugerida}»: confírmela."
        for doc in d.documentos:
            if not doc.formato_listo:
                return f"Suba el formato «{doc.titulo}» en Plantillas para esta etapa."
            bloqueos = [r for r in doc.requisitos if r["nivel"] == "bloqueante"]
            if bloqueos:
                return f"«{doc.titulo}»: {bloqueos[0]['mensaje']}"
            if doc.generado is None:
                return f"Genere «{doc.titulo}»."
            if doc.generado in {"borrador", "con_observaciones", "bloqueado"}:
                return f"Revise y verifique «{doc.titulo}» antes de radicar."
        if not todo["caso"].get("radicado") and d.etapa != "preparacion":
            return "Vincule el radicado de 23 dígitos o el enlace del expediente."
        return "Etapa al día. Vigile actuaciones y términos."
