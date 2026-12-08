"""Relato → propuesta de datos del caso, verificada contra el texto.

Garantías:
1. Cada dato propuesto trae su EVIDENCIA: una frase copiada del relato. Si la frase no está
   en el relato, el dato se descarta y se informa («sin respaldo literal»).
2. Fechas y montos propuestos por la IA deben coincidir con lo que el extractor determinista
   encontró en el relato; si no, se descartan.
3. Nada se guarda solo: la propuesta se muestra al abogado, que la acepta (o corrige) y
   entonces `ServicioCasos.aplicar_datos` la valida con el catálogo.
Sin IA, la propuesta incluye lo determinista (radicado, documento del demandado si se nombra
con su cédula) y el resto llega como preguntas de `completitud`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.gestor.agentes.enrutador import Enrutador, SinIA
from app.gestor.agentes.tareas import EXTRAER_DATOS
from app.gestor.casos.catalogo import Proceso
from app.gestor.extraccion import heuristica, pre_extractor
from app.gestor.nucleo.dinero import leer_monto
from app.gestor.nucleo.errores import DatoInvalido
from app.gestor.nucleo.texto import normalizar


@dataclass
class DatoPropuesto:
    clave: str
    valor: str
    evidencia: str
    origen: str  # "ia" | "determinista"


@dataclass
class PartePropuesta:
    rol: str
    nombre: str
    documento: str | None
    genero: str
    evidencia: str


@dataclass
class Propuesta:
    campos: list[DatoPropuesto] = field(default_factory=list)
    partes: list[PartePropuesta] = field(default_factory=list)
    hechos: list[tuple[str, date | None, str]] = field(default_factory=list)
    descartados: list[str] = field(default_factory=list)
    radicado: str | None = None
    uso_ia: str | None = None

    def como_dict(self) -> dict[str, Any]:
        return {
            "campos": [d.__dict__ for d in self.campos],
            "partes": [p.__dict__ for p in self.partes],
            "hechos": [{"texto": t, "fecha": f, "evidencia": e} for t, f, e in self.hechos],
            "descartados": self.descartados,
            "radicado": self.radicado,
            "uso_ia": self.uso_ia,
        }


def _esta_en(evidencia: str, relato_normalizado: str) -> bool:
    e = normalizar(evidencia)
    return len(e) >= 4 and e in relato_normalizado


def _instrucciones(proceso: Proceso, campos_comunes: tuple[Any, ...]) -> str:
    lineas = [f"Tipo de proceso: {proceso.nombre}.", "Claves de campo permitidas:"]
    for c in (*campos_comunes, *proceso.campos):
        opciones = f" (opciones: {', '.join(c.opciones)})" if c.opciones else ""
        lineas.append(f"- {c.clave}: {c.etiqueta} [{c.tipo}]{opciones}")
    lineas.append(
        "Roles de partes permitidos: "
        + ", ".join(f"{r.rol} ({r.etiqueta})" for r in proceso.partes)
    )
    return "\n".join(lineas)


class Extractor:
    def __init__(self, enrutador: Enrutador | None) -> None:
        self.enrutador = enrutador

    def proponer(
        self,
        relato: str,
        proceso: Proceso,
        campos_comunes: tuple[Any, ...] = (),
        caso_id: int | None = None,
        nombres_conocidos: tuple[str, ...] = (),
    ) -> Propuesta:
        hallazgos = pre_extractor.extraer(relato)
        propuesta = Propuesta()
        if radicados := [h for h in hallazgos if h.tipo == "radicado"]:
            propuesta.radicado = radicados[0].valor
        if self.enrutador is not None:
            entrada = f"{_instrucciones(proceso, campos_comunes)}\n\nRELATO:\n{relato}"
            try:
                datos, respuesta = self.enrutador.ejecutar_json(
                    EXTRAER_DATOS,
                    entrada,
                    _validar_forma,
                    caso_id=caso_id,
                    nombres=nombres_conocidos,
                )
            except SinIA as exc:
                propuesta.descartados.append(str(exc))
            else:
                propuesta.uso_ia = f"{respuesta.proveedor}:{respuesta.modelo}"
                self._verificar(datos, relato, proceso, campos_comunes, hallazgos, propuesta)
        self._completar_sin_ia(relato, proceso, propuesta)
        return propuesta

    @staticmethod
    def _completar_sin_ia(relato: str, proceso: Proceso, propuesta: Propuesta) -> None:
        """Lo determinista llena lo que la IA no propuso (o todo, si no hay IA)."""
        ya = {c.clave for c in propuesta.campos}
        for campo in heuristica.campos(relato, proceso):
            if campo.clave not in ya:
                propuesta.campos.append(
                    DatoPropuesto(campo.clave, campo.valor, campo.evidencia, "determinista")
                )
        if not propuesta.hechos:
            propuesta.hechos = heuristica.hechos(relato)

    def _verificar(
        self,
        datos: dict[str, Any],
        relato: str,
        proceso: Proceso,
        campos_comunes: tuple[Any, ...],
        hallazgos: list[pre_extractor.Hallazgo],
        propuesta: Propuesta,
    ) -> None:
        relato_n = normalizar(relato)
        campos = {c.clave: c for c in (*campos_comunes, *proceso.campos)}
        montos = pre_extractor.montos(hallazgos)
        fechas = pre_extractor.fechas(hallazgos)
        for clave, item in (datos.get("campos") or {}).items():
            valor, evidencia = str(item.get("valor", "")).strip(), str(item.get("evidencia", ""))
            if clave not in campos or not valor:
                continue
            if not _esta_en(evidencia, relato_n):
                propuesta.descartados.append(f"{campos[clave].etiqueta}: sin respaldo literal.")
                continue
            tipo = campos[clave].tipo
            try:
                if tipo == "monto" and leer_monto(valor) not in montos:
                    propuesta.descartados.append(
                        f"{campos[clave].etiqueta}: el monto no aparece así en el relato."
                    )
                    continue
                if tipo == "fecha" and date.fromisoformat(valor) not in fechas:
                    propuesta.descartados.append(
                        f"{campos[clave].etiqueta}: la fecha no aparece así en el relato."
                    )
                    continue
            except (DatoInvalido, ValueError):
                propuesta.descartados.append(f"{campos[clave].etiqueta}: valor ilegible.")
                continue
            propuesta.campos.append(DatoPropuesto(clave, valor, evidencia, "ia"))
        roles = {r.rol for r in proceso.partes}
        for parte in datos.get("partes") or []:
            nombre = str(parte.get("nombre", "")).strip()
            if parte.get("rol") not in roles or not nombre:
                continue
            if normalizar(nombre) not in relato_n:
                propuesta.descartados.append(f"Parte «{nombre}»: el nombre no está en el relato.")
                continue
            documento = str(parte.get("documento") or "").replace(".", "").strip() or None
            if documento and documento not in relato.replace(".", ""):
                documento = None
            genero = parte.get("genero") if parte.get("genero") in ("F", "M", "X") else "X"
            propuesta.partes.append(
                PartePropuesta(
                    parte["rol"], nombre, documento, genero, str(parte.get("evidencia", ""))
                )
            )
        for hecho in datos.get("hechos") or []:
            texto = str(hecho.get("texto", "")).strip()
            if not texto or not _esta_en(str(hecho.get("evidencia", "")), relato_n):
                continue
            try:
                fecha = date.fromisoformat(hecho["fecha"]) if hecho.get("fecha") else None
            except ValueError:
                fecha = None
            if fecha and fecha not in fechas:
                fecha = None
            propuesta.hechos.append((texto, fecha, str(hecho.get("evidencia", ""))))


def _validar_forma(datos: Any) -> dict[str, Any]:
    if not isinstance(datos, dict):
        raise ValueError("Se esperaba un objeto JSON.")
    if not isinstance(datos.get("campos", {}), dict):
        raise ValueError("«campos» debe ser un objeto.")
    for clave in ("partes", "hechos"):
        if not isinstance(datos.get(clave, []), list):
            raise ValueError(f"«{clave}» debe ser una lista.")
    return datos
