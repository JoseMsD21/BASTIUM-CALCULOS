"""Registro de formatos: los .docx del despacho mandan; las plantillas base son el respaldo.

Subir un formato = copiarlo a la carpeta de datos con su huella, inspeccionar sus variables
contra el diccionario y guardar a qué área, procesos y etapas sirve. Nada se usa en un caso
real hasta que el despacho lo apruebe. Cada cambio del archivo crea una versión nueva y obliga
a aprobarla otra vez.

Formas de cargar un formato:
1. Pantalla «Plantillas» (subir .docx).
2. `python -m bastium plantillas importar archivo.docx --clave … --titulo …`.
3. Dejar el .docx en `<datos>/plantillas/despacho/` con el mismo nombre que la clave y
   pulsar «Buscar formatos nuevos» (lee un .json del mismo nombre si existe).
"""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jinja2 import Environment, TemplateSyntaxError, nodes

from app.gestor.casos.catalogo import Catalogo
from app.gestor.documentos.diccionario import es_valida, variables_validas
from app.gestor.documentos.plantillas_base import PLANTILLAS
from app.gestor.documentos.render import preparar
from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado
from app.gestor.nucleo.huella import huella_archivo, json_canonico
from app.gestor.plataforma.bd import transaccion
from app.gestor.plataforma.contexto import Contexto

TIPOS = (
    "demanda",
    "contestacion",
    "liquidacion",
    "tutela",
    "peticion",
    "memorial",
    "recurso",
    "poder",
    "incidente",
    "informe",
    "escrito",
)
_PARTES = re.compile(r"word/(document|header\d*|footer\d*)\.xml$")
_CLAVE = re.compile(r"^[a-z0-9_]{3,60}$")
# Reglas por defecto según el tipo de escrito (ver checklists.py).
CHECKLIST_POR_TIPO = {
    "demanda": ["art82_cgp"],
    "contestacion": ["notificaciones"],
    "tutela": ["tutela_d2591"],
    "peticion": ["peticion_l1755"],
    "poder": ["poder"],
    "liquidacion": ["liquidacion"],
    "memorial": ["radicado"],
    "recurso": ["radicado"],
    "incidente": ["radicado"],
}
TIPO_BASE = {
    "demanda_ejecutiva_alimentos": "demanda",
    "demanda_fijacion_alimentos": "demanda",
    "demanda_ejecutiva_singular": "demanda",
    "liquidacion_credito": "liquidacion",
    "poder_especial": "poder",
    "accion_tutela": "tutela",
    "derecho_peticion": "peticion",
    "memorial_impulso": "memorial",
    "informe_estado_cliente": "informe",
}


@dataclass
class InformeVariables:
    variables: list[str] = field(default_factory=list)
    desconocidas: list[str] = field(default_factory=list)
    secciones_ia: list[str] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)
    usa_liquidacion: bool = False

    @property
    def valida(self) -> bool:
        return not self.desconocidas and not self.errores


@dataclass(frozen=True)
class Plantilla:
    clave: str
    titulo: str
    tipo: str
    ruta: Path
    huella: str
    origen: str  # base | despacho
    area: str = "*"
    procesos: tuple[str, ...] = ("*",)
    etapas: tuple[str, ...] = ("*",)
    checklist: tuple[str, ...] = ()
    secciones_ia: tuple[str, ...] = ()
    requiere_liquidacion: bool = False
    revisada: bool = False
    version: int = 1
    desconocidas: tuple[str, ...] = ()

    def sirve_para(self, proceso: str, area: str, etapa: str) -> bool:
        return (
            (self.area in ("*", area))
            and ("*" in self.procesos or proceso in self.procesos)
            and ("*" in self.etapas or etapa in self.etapas)
        )


_METODOS = {
    "split",
    "upper",
    "lower",
    "title",
    "capitalize",
    "strip",
    "replace",
    "join",
    "items",
    "get",
    "startswith",
    "endswith",
    "format",
}


def _sin_metodo(ruta: str) -> str:
    """`despacho.abogado.split` -> `despacho.abogado` (llamadas a métodos de texto)."""
    base, _, ultimo = ruta.rpartition(".")
    return base if base and ultimo in _METODOS else ruta


def _rutas_de(nodo: nodes.Node, locales: set[str]) -> list[str]:
    """Rutas `a.b.c` usadas en una expresión, ignorando variables locales de bucles."""
    if isinstance(nodo, nodes.Getattr):
        base = _rutas_de(nodo.node, locales)
        if len(base) == 1 and isinstance(nodo.node, (nodes.Name, nodes.Getattr)):
            return [f"{base[0]}.{nodo.attr}"]
        return base
    if isinstance(nodo, nodes.Name):
        return [] if nodo.name in locales or nodo.name == "loop" else [nodo.name]
    salida = []
    for hijo in nodo.iter_child_nodes():
        salida.extend(_rutas_de(hijo, locales))
    return salida


def _nombres(objetivo: nodes.Node) -> set[str]:
    """Nombres que liga un `for`/`set` (el objetivo puede ser un nombre o una tupla)."""
    propios = {objetivo.name} if isinstance(objetivo, nodes.Name) else set()
    return propios | {n.name for n in objetivo.find_all(nodes.Name)}


def _recorrer(nodo: nodes.Node, locales: set[str], rutas: set[str]) -> None:
    if isinstance(nodo, nodes.For):
        rutas.update(_rutas_de(nodo.iter, locales))
        nuevas = _nombres(nodo.target)
        for hijo in (*nodo.body, *nodo.else_, *([nodo.test] if nodo.test else [])):
            _recorrer(hijo, locales | nuevas, rutas)
        return
    if isinstance(nodo, (nodes.Getattr, nodes.Name)):
        rutas.update(_rutas_de(nodo, locales))
        return
    for hijo in nodo.iter_child_nodes():
        _recorrer(hijo, locales, rutas)


def inspeccionar(ruta: Path, catalogo: Catalogo) -> InformeVariables:
    """Lee el .docx, une los runs partidos y clasifica cada variable usada."""
    informe = InformeVariables()
    try:
        with zipfile.ZipFile(ruta) as zf:
            partes = {n: zf.read(n).decode("utf-8") for n in zf.namelist() if _PARTES.match(n)}
    except (zipfile.BadZipFile, KeyError, UnicodeDecodeError) as exc:
        raise DatoInvalido("El archivo no es un documento de Word (.docx) válido.") from exc
    if "word/document.xml" not in partes:
        raise DatoInvalido("El .docx no tiene cuerpo (word/document.xml).")
    entorno = Environment()
    rutas: set[str] = set()
    for nombre, xml in partes.items():
        fuente = preparar(xml)
        try:
            arbol = entorno.parse(fuente)
        except TemplateSyntaxError as exc:
            texto = re.sub(
                r"<[^>]+>",
                "",
                fuente.splitlines()[exc.lineno - 1]
                if exc.lineno and exc.lineno <= len(fuente.splitlines())
                else "",
            )
            informe.errores.append(f"{nombre}: {exc.message} cerca de «{texto.strip()[:80]}»")
            # Aun con un error de sintaxis, se revisan las variables simples una por una
            # (sin contar como desconocidas las variables de los ciclos `for`).
            de_ciclo = set(re.findall(r"\{%-?\s*(?:p|tr|tc|r)?\s*for\s+(\w+)", fuente))
            de_ciclo |= {"loop"}
            for expresion in re.findall(r"\{\{.*?\}\}", fuente, re.DOTALL):
                try:
                    _recorrer(entorno.parse(expresion), de_ciclo, rutas)
                except TemplateSyntaxError:
                    informe.errores.append(f"{nombre}: expresión inválida {expresion[:60]}")
            continue
        asignadas = {n for a in arbol.find_all(nodes.Assign) for n in _nombres(a.target)}
        _recorrer(arbol, asignadas, rutas)
    rutas = {_sin_metodo(r) for r in rutas}
    validas = variables_validas(catalogo)
    informe.variables = sorted(rutas)
    informe.desconocidas = sorted(r for r in rutas if not es_valida(r, validas))
    informe.secciones_ia = sorted(
        r.split(".", 1)[1] for r in rutas if r.startswith("ia.") and r.count(".") == 1
    )
    informe.usa_liquidacion = any(r.startswith("liquidacion.") for r in rutas)
    return informe


class RegistroPlantillas:
    def __init__(self, ctx: Contexto, catalogo: Catalogo) -> None:
        self.ctx = ctx
        self.catalogo = catalogo

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    @property
    def carpeta(self) -> Path:
        return self.ctx.config.carpeta_plantillas / "despacho"

    # ── Base ─────────────────────────────────────────────────────────────────────────────
    def _base(self, clave: str) -> Plantilla | None:
        base = PLANTILLAS.get(clave)
        if base is None:
            return None
        ruta = self.ctx.config.carpeta_plantillas / f"{clave}.docx"
        if not ruta.exists():
            base.construir().guardar(ruta)
        tipo = TIPO_BASE.get(clave, "escrito")
        checklist = list(CHECKLIST_POR_TIPO.get(tipo, []))
        if clave.startswith("demanda_ejecutiva"):
            checklist.append("art422_cgp")
        if "alimentos" in clave:
            checklist.append("alimentos_nna")
        return Plantilla(
            clave,
            base.titulo,
            tipo,
            ruta,
            huella_archivo(ruta),
            "base",
            checklist=tuple(checklist),
            requiere_liquidacion=base.requiere_liquidacion,
            revisada=base.revisada_por_despacho,
        )

    # ── Despacho ─────────────────────────────────────────────────────────────────────────
    def registrar(
        self,
        archivo: Path,
        clave: str,
        titulo: str,
        *,
        tipo: str = "escrito",
        area: str = "*",
        procesos: list[str] | None = None,
        etapas: list[str] | None = None,
        checklist: list[str] | None = None,
        requiere_liquidacion: bool | None = None,
    ) -> tuple[Plantilla, InformeVariables]:
        """Registra (o versiona) un formato. Vuelve a quedar sin aprobar si cambió."""
        clave = clave.strip().lower()
        if not _CLAVE.match(clave):
            raise DatoInvalido(
                "La clave usa minúsculas, números y guion bajo (3 a 60): "
                "demanda_ejecutiva_alimentos."
            )
        if not titulo.strip():
            raise DatoInvalido("El formato necesita un título.")
        if tipo not in TIPOS:
            raise DatoInvalido(f"Tipo de escrito: {', '.join(TIPOS)}.")
        if area != "*" and area not in self.catalogo.areas:
            raise DatoInvalido(f"Área desconocida: {area}.")
        procesos = procesos or ["*"]
        for codigo in procesos:
            if codigo != "*":
                self.catalogo.proceso(codigo)
        informe = inspeccionar(Path(archivo), self.catalogo)
        huella = huella_archivo(Path(archivo))
        anterior = self._bd.execute(
            "SELECT * FROM plantillas_despacho WHERE despacho_id = ? AND clave = ?",
            (self.ctx.despacho_id, clave),
        ).fetchone()
        if anterior and anterior["huella"] == huella:
            version = anterior["version"]
        else:
            version = (anterior["version"] + 1) if anterior else 1
        self.carpeta.mkdir(parents=True, exist_ok=True)
        destino = self.carpeta / f"{clave}-v{version}.docx"
        if Path(archivo).resolve() != destino.resolve():
            shutil.copyfile(archivo, destino)
        reglas = checklist if checklist is not None else CHECKLIST_POR_TIPO.get(tipo, [])
        liquidacion = (
            informe.usa_liquidacion if requiere_liquidacion is None else requiere_liquidacion
        )
        ahora = self.ctx.ahora_iso()
        revisada = int(bool(anterior and anterior["huella"] == huella and anterior["revisada"]))
        with transaccion(self._bd):
            self._bd.execute(
                "INSERT INTO plantillas_despacho (despacho_id, clave, titulo, tipo, area,"
                " procesos_json, etapas_json, ruta, huella, version, variables_json,"
                " desconocidas_json, secciones_ia_json, checklist_json, requiere_liquidacion,"
                " revisada, activa, creado_en, actualizado_en)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?,?)"
                " ON CONFLICT (despacho_id, clave) DO UPDATE SET titulo = excluded.titulo,"
                " tipo = excluded.tipo, area = excluded.area,"
                " procesos_json = excluded.procesos_json, etapas_json = excluded.etapas_json,"
                " ruta = excluded.ruta, huella = excluded.huella, version = excluded.version,"
                " variables_json = excluded.variables_json,"
                " desconocidas_json = excluded.desconocidas_json,"
                " secciones_ia_json = excluded.secciones_ia_json,"
                " checklist_json = excluded.checklist_json,"
                " requiere_liquidacion = excluded.requiere_liquidacion,"
                " revisada = excluded.revisada, activa = 1,"
                " actualizado_en = excluded.actualizado_en",
                (
                    self.ctx.despacho_id,
                    clave,
                    titulo.strip(),
                    tipo,
                    area,
                    json_canonico(procesos),
                    json_canonico(etapas or ["*"]),
                    str(destino),
                    huella,
                    version,
                    json_canonico(informe.variables),
                    json_canonico(informe.desconocidas),
                    json_canonico(informe.secciones_ia),
                    json_canonico(reglas),
                    int(liquidacion),
                    revisada,
                    ahora,
                    ahora,
                ),
            )
            self.ctx.auditar(
                "PLANTILLA",
                "plantilla",
                clave,
                {"version": version, "huella": huella, "desconocidas": informe.desconocidas},
            )
        return self.obtener(clave), informe

    def aprobar(self, clave: str) -> None:
        """Aprobación del despacho. Se niega si el formato tiene variables o errores."""
        fila = self._fila(clave)
        if json.loads(fila["desconocidas_json"]):
            raise DatoInvalido(
                "El formato usa variables que Bastium no conoce: corríjalas antes de aprobarlo."
            )
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE plantillas_despacho SET revisada = 1, actualizado_en = ? WHERE id = ?",
                (self.ctx.ahora_iso(), fila["id"]),
            )
            self.ctx.auditar(
                "PLANTILLA_APROBADA", "plantilla", clave, {"version": fila["version"]}
            )

    def desactivar(self, clave: str) -> None:
        fila = self._fila(clave)
        self._bd.execute("UPDATE plantillas_despacho SET activa = 0 WHERE id = ?", (fila["id"],))

    def _fila(self, clave: str) -> sqlite3.Row:
        fila = self._bd.execute(
            "SELECT * FROM plantillas_despacho WHERE despacho_id = ? AND clave = ?",
            (self.ctx.despacho_id, clave),
        ).fetchone()
        if fila is None:
            raise NoEncontrado(f"No hay formato del despacho con clave «{clave}».")
        return fila

    def _de_fila(self, f: sqlite3.Row) -> Plantilla:
        return Plantilla(
            clave=f["clave"],
            titulo=f["titulo"],
            tipo=f["tipo"],
            ruta=Path(f["ruta"]),
            huella=f["huella"],
            origen="despacho",
            area=f["area"],
            procesos=tuple(json.loads(f["procesos_json"])),
            etapas=tuple(json.loads(f["etapas_json"])),
            checklist=tuple(json.loads(f["checklist_json"])),
            secciones_ia=tuple(json.loads(f["secciones_ia_json"])),
            requiere_liquidacion=bool(f["requiere_liquidacion"]),
            revisada=bool(f["revisada"]),
            version=f["version"],
            desconocidas=tuple(json.loads(f["desconocidas_json"])),
        )

    # ── Consulta ─────────────────────────────────────────────────────────────────────────
    def obtener(self, clave: str) -> Plantilla:
        fila = self._bd.execute(
            "SELECT * FROM plantillas_despacho WHERE despacho_id = ? AND clave = ? AND activa = 1",
            (self.ctx.despacho_id, clave),
        ).fetchone()
        if fila is not None:
            return self._de_fila(fila)
        base = self._base(clave)
        if base is None:
            raise NoEncontrado(f"No hay formato «{clave}». Súbalo en Plantillas.")
        return base

    def listar(self) -> list[Plantilla]:
        propias = {
            f["clave"]: self._de_fila(f)
            for f in self._bd.execute(
                "SELECT * FROM plantillas_despacho WHERE despacho_id = ? AND activa = 1"
                " ORDER BY titulo",
                (self.ctx.despacho_id,),
            )
        }
        bases = [b for c in PLANTILLAS if c not in propias and (b := self._base(c))]
        return [*propias.values(), *bases]

    def para_caso(
        self, proceso: str, area: str, etapa: str, sugeridas: tuple[str, ...] = ()
    ) -> list[Plantilla]:
        """Formatos útiles para el caso: los sugeridos por el catálogo para la etapa primero,
        luego los del despacho que declaran servir para ese proceso y etapa."""
        todas = {p.clave: p for p in self.listar()}
        orden = [todas[c] for c in sugeridas if c in todas]
        orden += [
            p
            for p in todas.values()
            if p.origen == "despacho" and p not in orden and p.sirve_para(proceso, area, etapa)
        ]
        return orden

    def escanear_carpeta(self) -> list[tuple[str, InformeVariables]]:
        """Registra los .docx dejados a mano en `plantillas/despacho/` (nombre = clave)."""
        self.carpeta.mkdir(parents=True, exist_ok=True)
        hechos = []
        for docx in sorted(self.carpeta.glob("*.docx")):
            if re.search(r"-v\d+$", docx.stem) or docx.name.startswith("~$"):
                continue
            meta: dict[str, Any] = {}
            sidecar = docx.with_suffix(".json")
            if sidecar.exists():
                meta = json.loads(sidecar.read_text(encoding="utf-8"))
            clave = meta.get("clave", docx.stem.lower())
            _, informe = self.registrar(
                docx,
                clave,
                meta.get("titulo", docx.stem.replace("_", " ").capitalize()),
                tipo=meta.get("tipo", "escrito"),
                area=meta.get("area", "*"),
                procesos=meta.get("procesos"),
                etapas=meta.get("etapas"),
                checklist=meta.get("checklist"),
                requiere_liquidacion=meta.get("requiere_liquidacion"),
            )
            hechos.append((clave, informe))
        return hechos
