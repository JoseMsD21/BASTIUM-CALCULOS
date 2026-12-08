"""Catálogo de procesos (tabla de datos, Sprint 120 Q6): campos, partes, etapas, documentos,
términos por actuación y plazos sustantivos de cada tipo de proceso.

El despacho puede reemplazar el catálogo poniendo su versión en
`<carpeta de datos>/catalogo_procesos.json`; si existe, se usa esa.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.gestor.nucleo.calendario import PerfilCalendario
from app.gestor.nucleo.errores import NoEncontrado

RUTA_CATALOGO = Path(__file__).resolve().parent / "catalogo_procesos.json"
TIPOS_CAMPO = frozenset({"texto", "fecha", "monto", "entero", "opcion", "booleano", "porcentaje"})


@dataclass(frozen=True)
class Campo:
    clave: str
    etiqueta: str
    tipo: str
    requerido: bool
    pregunta: str
    opciones: tuple[str, ...] = ()
    ayuda: str = ""


@dataclass(frozen=True)
class RolParte:
    rol: str
    etiqueta: str
    multiple: bool = False


@dataclass(frozen=True)
class Etapa:
    clave: str
    nombre: str
    documentos: tuple[str, ...]


@dataclass(frozen=True)
class PlazoSustantivo:
    desde_campo: str
    cantidad: int
    unidad: str
    descripcion: str
    norma: str


@dataclass(frozen=True)
class TerminoActuacion:
    tipo: str
    aplica_a: str
    cantidad: int
    unidad: str
    descripcion: str
    norma: str
    clase: str | None = None
    clase_excluida: str | None = None


@dataclass(frozen=True)
class Proceso:
    codigo: str
    area: str
    nombre: str
    clase: str
    via: str
    competencia: str
    perfil_calendario: PerfilCalendario
    modulo_calculo: str
    revisado_por_despacho: bool
    partes: tuple[RolParte, ...]
    campos: tuple[Campo, ...]
    etapas: tuple[Etapa, ...]
    normas_base: tuple[str, ...]
    plazos_sustantivos: tuple[PlazoSustantivo, ...] = field(default_factory=tuple)

    def campo(self, clave: str) -> Campo | None:
        return next((c for c in self.campos if c.clave == clave), None)

    def etapa(self, clave: str) -> Etapa:
        for etapa in self.etapas:
            if etapa.clave == clave:
                return etapa
        raise NoEncontrado(f"La etapa «{clave}» no existe en «{self.nombre}».")

    @property
    def etapa_inicial(self) -> str:
        return self.etapas[0].clave


@dataclass(frozen=True)
class Catalogo:
    version: str
    areas: dict[str, str]
    campos_comunes: tuple[Campo, ...]
    procesos: dict[str, Proceso]
    terminos_por_actuacion: tuple[TerminoActuacion, ...]

    def proceso(self, codigo: str) -> Proceso:
        try:
            return self.procesos[codigo]
        except KeyError as exc:
            raise NoEncontrado(f"Tipo de proceso desconocido: {codigo}") from exc

    def por_area(self) -> dict[str, list[Proceso]]:
        agrupados: dict[str, list[Proceso]] = {a: [] for a in self.areas}
        for proceso in self.procesos.values():
            agrupados.setdefault(proceso.area, []).append(proceso)
        return agrupados

    def terminos_para(
        self, tipo_actuacion: str, clase: str, rol_cliente: str
    ) -> list[TerminoActuacion]:
        """Términos que una actuación abre para el cliente según su rol y la clase de proceso."""
        resultado = []
        for t in self.terminos_por_actuacion:
            if t.tipo != tipo_actuacion:
                continue
            if t.clase and t.clase != clase:
                continue
            if t.clase_excluida and t.clase_excluida == clase:
                continue
            if t.aplica_a not in ("ambos", rol_cliente):
                continue
            resultado.append(t)
        return resultado


def _campo(d: dict[str, Any]) -> Campo:
    if d["tipo"] not in TIPOS_CAMPO:
        raise ValueError(f"Tipo de campo inválido: {d['tipo']} ({d['clave']})")
    return Campo(
        clave=d["clave"],
        etiqueta=d["etiqueta"],
        tipo=d["tipo"],
        requerido=bool(d.get("requerido", False)),
        pregunta=d["pregunta"],
        opciones=tuple(d.get("opciones", ())),
        ayuda=d.get("ayuda", ""),
    )


def construir(datos: dict[str, Any]) -> Catalogo:
    procesos: dict[str, Proceso] = {}
    for p in datos["procesos"]:
        if p["codigo"] in procesos:
            raise ValueError(f"Código de proceso repetido: {p['codigo']}")
        if p["area"] not in datos["areas"]:
            raise ValueError(f"Área desconocida en {p['codigo']}: {p['area']}")
        campos = tuple(_campo(c) for c in p["campos"])
        claves = [c.clave for c in campos]
        if len(set(claves)) != len(claves):
            raise ValueError(f"Campos repetidos en {p['codigo']}")
        plazos = tuple(PlazoSustantivo(**x) for x in p.get("plazos_sustantivos", ()))
        for plazo in plazos:
            if plazo.desde_campo not in claves:
                raise ValueError(
                    f"{p['codigo']}: el plazo usa un campo inexistente ({plazo.desde_campo})"
                )
        procesos[p["codigo"]] = Proceso(
            codigo=p["codigo"],
            area=p["area"],
            nombre=p["nombre"],
            clase=p["clase"],
            via=p["via"],
            competencia=p["competencia"],
            perfil_calendario=PerfilCalendario(p["perfil_calendario"]),
            modulo_calculo=p["modulo_calculo"],
            revisado_por_despacho=bool(p.get("revisado_por_despacho", False)),
            partes=tuple(RolParte(**r) for r in p["partes"]),
            campos=campos,
            etapas=tuple(
                Etapa(e["clave"], e["nombre"], tuple(e["documentos"])) for e in p["etapas"]
            ),
            normas_base=tuple(p["normas_base"]),
            plazos_sustantivos=plazos,
        )
    return Catalogo(
        version=datos["version"],
        areas=dict(datos["areas"]),
        campos_comunes=tuple(_campo(c) for c in datos.get("campos_comunes", ())),
        procesos=procesos,
        terminos_por_actuacion=tuple(
            TerminoActuacion(**t) for t in datos.get("terminos_por_actuacion", ())
        ),
    )


@lru_cache(maxsize=4)
def _cargar(ruta: str, marca: int) -> Catalogo:
    with open(ruta, encoding="utf-8") as archivo:
        return construir(json.load(archivo))


def cargar_catalogo(carpeta_datos: Path | None = None) -> Catalogo:
    """Catálogo del despacho si existe en su carpeta de datos; si no, el que trae Bastium."""
    ruta = RUTA_CATALOGO
    if carpeta_datos is not None and (carpeta_datos / "catalogo_procesos.json").exists():
        ruta = carpeta_datos / "catalogo_procesos.json"
    return _cargar(str(ruta), ruta.stat().st_mtime_ns)
