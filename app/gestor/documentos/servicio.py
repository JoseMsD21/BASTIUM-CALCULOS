"""Generación de escritos: formato → requisitos legales → contexto → .docx → verificación →
paquete de evidencia → registro.

Funciona «como una macro»: los datos del caso llenan el formato del despacho sin IA. La IA
solo entra si el formato tiene secciones `{{ ia.<nombre> }}` (las redacta el orquestador con
fuentes verificadas) y en la revisión por un segundo modelo. Cuando el abogado sube la versión
que de verdad radicó, Bastium mide qué corrigió: esa diferencia alimenta el control de calidad.
"""

from __future__ import annotations

import difflib
import json
import re
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from app.gestor.agentes.enrutador import Enrutador
from app.gestor.casos.servicio import ServicioCasos
from app.gestor.conocimiento import citas
from app.gestor.conocimiento.corpus import Corpus
from app.gestor.documentos import checklists, paquete
from app.gestor.documentos.checklists import Requisito
from app.gestor.documentos.contexto import construir_contexto, secciones_ia
from app.gestor.documentos.registro import Plantilla, RegistroPlantillas
from app.gestor.documentos.render import renderizar, restos_de_plantilla, texto_docx
from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado, ReglaIncumplida
from app.gestor.nucleo.huella import huella_archivo, json_canonico
from app.gestor.nucleo.texto import FECHA_NUMERICA, FECHA_TEXTO
from app.gestor.plataforma.bd import transaccion
from app.gestor.plataforma.contexto import Contexto
from app.gestor.verificador.servicio import Informe, revisar_argumentos, verificar_texto

PENDIENTE_IA = "[Sección «{}» pendiente de redacción: complete o pida la redacción asistida.]"


def _nombre_seguro(texto: str) -> str:
    return re.sub(r"[^\w.-]+", "_", texto, flags=re.UNICODE).strip("_")[:60]


def clasificar_cambio(texto: str) -> str:
    """Qué tipo de corrección hizo el abogado en un fragmento."""
    if re.search(r"\$\s?\d|\d{1,3}(?:\.\d{3})+", texto):
        return "cifras"
    if FECHA_TEXTO.search(texto) or FECHA_NUMERICA.search(texto):
        return "fechas"
    if citas.encontrar(texto):
        return "citas"
    if (
        re.search(r"\b(?:señor|señora|identificad[oa]|el|la)\b", texto, re.IGNORECASE)
        and len(texto.split()) <= 4
    ):
        return "concordancia"
    if re.search(r"\b[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+ [A-ZÁÉÍÓÚÑ][a-záéíóúñ]+", texto):
        return "nombres"
    return "redaccion"


def comparar_versiones(generado: str, final: str, maximo: int = 30) -> dict[str, Any]:
    """Diferencias por palabras entre el borrador de Bastium y la versión radicada."""
    a, b = generado.split(), final.split()
    comparador = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    por_tipo: dict[str, int] = {}
    ejemplos = []
    for operacion, i1, i2, j1, j2 in comparador.get_opcodes():
        if operacion == "equal":
            continue
        antes, despues = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        tipo = clasificar_cambio(f"{antes} {despues}")
        por_tipo[tipo] = por_tipo.get(tipo, 0) + 1
        if len(ejemplos) < maximo:
            ejemplos.append({"tipo": tipo, "antes": antes[:200], "despues": despues[:200]})
    return {
        "similitud": f"{comparador.ratio():.4f}",
        "cambios": sum(por_tipo.values()),
        "por_tipo": por_tipo,
        "ejemplos": ejemplos,
    }


class ServicioDocumentos:
    def __init__(
        self,
        ctx: Contexto,
        casos: ServicioCasos,
        corpus: Corpus | None = None,
        enrutador: Enrutador | None = None,
    ) -> None:
        self.ctx = ctx
        self.casos = casos
        self.corpus = corpus
        self.enrutador = enrutador
        self.registro = RegistroPlantillas(ctx, casos.catalogo)

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    # ── Preparación ──────────────────────────────────────────────────────────────────────
    def sugeridos(self, caso_id: int) -> list[dict[str, Any]]:
        """Formatos de la etapa actual (catálogo) y los del despacho que sirven al caso."""
        caso = self.casos.obtener(caso_id)
        proceso = caso["proceso"]
        etapa = proceso.etapa(caso["caso"]["etapa"])
        disponibles = self.registro.para_caso(
            proceso.codigo, proceso.area, etapa.clave, etapa.documentos
        )
        claves = {p.clave for p in disponibles}
        salida = [self._resumen(p, en_etapa=p.clave in etapa.documentos) for p in disponibles]
        salida += [
            {
                "clave": c,
                "titulo": c.replace("_", " ").capitalize(),
                "disponible": False,
                "en_etapa": True,
                "origen": "faltante",
                "revisada": False,
                "requiere_liquidacion": False,
            }
            for c in etapa.documentos
            if c not in claves
        ]
        return salida

    def _resumen(self, p: Plantilla, en_etapa: bool) -> dict[str, Any]:
        return {
            "clave": p.clave,
            "titulo": p.titulo,
            "disponible": True,
            "en_etapa": en_etapa,
            "origen": p.origen,
            "revisada": p.revisada,
            "requiere_liquidacion": p.requiere_liquidacion,
        }

    def contexto(
        self,
        caso_id: int,
        *,
        hoy: date | None = None,
        extras: dict[str, Any] | None = None,
        secciones: dict[str, str] | None = None,
        conocimiento: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        caso = self.casos.obtener(caso_id)
        datos = dict(extras or {})
        if secciones is not None:
            datos["ia"] = secciones_ia(secciones)
        if conocimiento is not None:
            datos["conocimiento"] = conocimiento
        return construir_contexto(
            caso,
            self.casos.catalogo,
            dict(self.ctx.config.seccion("despacho")),
            self.casos.ultima_liquidacion(caso_id),
            hoy or self.ctx.reloj.hoy(),
            datos,
        )

    def requisitos(self, caso_id: int, clave: str) -> list[Requisito]:
        """Requisitos legales que el caso no cumple aún para este formato (vista previa)."""
        plantilla = self.registro.obtener(clave)
        return checklists.revisar(plantilla.checklist, self.contexto(caso_id))

    # ── Generación ───────────────────────────────────────────────────────────────────────
    def generar(
        self,
        caso_id: int,
        clave: str,
        extras: dict[str, Any] | None = None,
        hoy: date | None = None,
        *,
        forzar: bool = False,
        secciones: dict[str, str] | None = None,
        conocimiento: list[dict[str, Any]] | None = None,
        redactor: str | None = None,
        revisar_con_ia: bool = True,
        armar_paquete: bool = True,
    ) -> dict[str, Any]:
        """Genera, verifica y registra. `forzar=True` produce un borrador aunque falten
        requisitos bloqueantes (queda en estado «bloqueado» con la lista de faltantes)."""
        plantilla = self.registro.obtener(clave)
        if plantilla.desconocidas:
            raise DatoInvalido(
                "El formato usa variables que Bastium no conoce: "
                f"{', '.join(plantilla.desconocidas)}. Corríjalo en Plantillas."
            )
        caso = self.casos.obtener(caso_id)
        liquidacion = self.casos.ultima_liquidacion(caso_id)
        if plantilla.requiere_liquidacion and liquidacion is None:
            raise ReglaIncumplida("Este escrito lleva la liquidación: liquide primero el caso.")
        hoy = hoy or self.ctx.reloj.hoy()
        textos = dict(secciones or {})
        pendientes = [s for s in plantilla.secciones_ia if not textos.get(s)]
        for seccion in pendientes:
            textos[seccion] = PENDIENTE_IA.format(seccion)
        contexto = self.contexto(
            caso_id, hoy=hoy, extras=extras, secciones=textos, conocimiento=conocimiento
        )
        requisitos = checklists.revisar(plantilla.checklist, contexto)
        bloqueantes = [r for r in requisitos if r.nivel == "bloqueante"]
        if bloqueantes and not forzar:
            raise ReglaIncumplida(
                "Faltan requisitos para este escrito: " + " ".join(r.mensaje for r in bloqueantes),
                detalle={"requisitos": [r.__dict__ for r in bloqueantes]},
            )
        version = self._bd.execute(
            "SELECT COALESCE(MAX(version), 0) + 1 FROM documentos WHERE caso_id = ? AND "
            "plantilla = ?",
            (caso_id, clave),
        ).fetchone()[0]
        carpeta = (
            self.ctx.config.carpeta_casos / _nombre_seguro(caso["caso"]["codigo"]) / "documentos"
        )
        destino = carpeta / f"{clave}-v{version}.docx"
        renderizar(plantilla.ruta, contexto, destino)
        texto = texto_docx(destino)
        fechas_ok = {date.fromisoformat(t["vencimiento"]) for t in caso["terminos"]}
        informe = verificar_texto(texto, contexto, self.corpus, hoy, fechas_ok)
        for resto in restos_de_plantilla(texto):
            if resto == "None":
                informe.agregar(
                    "advertencia",
                    "plantilla",
                    "Quedó la palabra «None»: un dato vacío se imprimió sin valor.",
                )
        for r in requisitos:
            informe.agregar(r.nivel, f"requisito_{r.regla}", r.mensaje)
        for seccion in pendientes:
            informe.agregar(
                "advertencia",
                "seccion_ia",
                f"La sección «{seccion}» quedó pendiente de redacción.",
            )
        if not plantilla.revisada:
            origen = "Plantilla base de Bastium" if plantilla.origen == "base" else "Formato"
            informe.agregar(
                "informativa", "plantilla", f"{origen} aún no aprobado por el despacho."
            )
        if revisar_con_ia and self.corpus is not None and self.enrutador is not None:
            revisar_argumentos(
                informe,
                texto,
                contexto,
                self.corpus,
                self.enrutador,
                redactor=redactor,
                caso_id=caso_id,
            )
        huella = huella_archivo(destino)
        with transaccion(self._bd):
            cursor = self._bd.execute(
                "INSERT INTO documentos (caso_id, plantilla, titulo, version, ruta, huella,"
                " estado, informe_json, creado_en) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    caso_id,
                    clave,
                    plantilla.titulo,
                    version,
                    str(destino),
                    huella,
                    informe.estado,
                    json_canonico(informe.como_dict()),
                    self.ctx.ahora_iso(),
                ),
            )
            documento_id = int(cursor.lastrowid)
            self.ctx.auditar(
                "DOCUMENTO",
                "caso",
                caso_id,
                {
                    "plantilla": clave,
                    "version": version,
                    "huella": huella,
                    "estado": informe.estado,
                    "formato": plantilla.origen,
                    "formato_version": plantilla.version,
                },
            )
            for h in informe.hallazgos:
                if h.nivel == "bloqueante":
                    self.ctx.registrar_calidad(
                        "documentos",
                        "bloqueo_verificador",
                        f"{clave}: {h.mensaje}",
                        severidad="alta",
                        caso_id=caso_id,
                        documento_id=documento_id,
                        datos={"control": h.control},
                    )
        ruta_paquete = None
        if armar_paquete:
            ruta_paquete = paquete.armar(destino, informe.como_dict(), liquidacion)
        return {
            "id": documento_id,
            "ruta": destino,
            "huella": huella,
            "version": version,
            "estado": informe.estado,
            "informe": informe.como_dict(),
            "paquete": ruta_paquete,
            "texto": texto,
            "plantilla": plantilla,
        }

    # ── Consulta y ciclo de vida ─────────────────────────────────────────────────────────
    def informe(self, documento_id: int) -> dict[str, Any]:
        fila = self._bd.execute(
            "SELECT * FROM documentos WHERE id = ?", (documento_id,)
        ).fetchone()
        if fila is None:
            raise NoEncontrado("El documento no existe.")
        adversarial = [
            dict(r) | {"ataques": json.loads(r["ataques_json"])}
            for r in self._bd.execute(
                "SELECT * FROM revisiones_adversariales WHERE documento_id = ? ORDER BY id",
                (documento_id,),
            )
        ]
        envios = [
            dict(r)
            for r in self._bd.execute(
                "SELECT * FROM envios_abogado WHERE documento_id = ? ORDER BY id DESC",
                (documento_id,),
            )
        ]
        return dict(fila) | {
            "informe": json.loads(fila["informe_json"] or "{}"),
            "cambios": json.loads(fila["cambios_json"] or "null"),
            "adversarial": adversarial,
            "envios": envios,
        }

    def reverificar(self, documento_id: int) -> Informe:
        """Vuelve a verificar un documento que el abogado editó a mano en Word."""
        doc = self.informe(documento_id)
        contexto = self.contexto(doc["caso_id"])
        texto = texto_docx(Path(doc["ruta"]))
        informe = verificar_texto(texto, contexto, self.corpus, self.ctx.reloj.hoy())
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE documentos SET estado = ?, informe_json = ?, huella = ? WHERE id = ?",
                (
                    informe.estado,
                    json_canonico(informe.como_dict()),
                    huella_archivo(Path(doc["ruta"])),
                    documento_id,
                ),
            )
        return informe

    def registrar_version_final(self, documento_id: int, archivo: Path) -> dict[str, Any]:
        """Guarda la versión que el abogado radicó, la verifica y mide sus correcciones."""
        doc = self.informe(documento_id)
        original = Path(doc["ruta"])
        destino = original.with_name(f"{original.stem}-final.docx")
        destino.write_bytes(Path(archivo).read_bytes())
        try:
            final = texto_docx(destino)
        except Exception as exc:  # archivo dañado o que no es Word
            destino.unlink(missing_ok=True)
            raise DatoInvalido("El archivo no es un .docx legible.") from exc
        cambios = comparar_versiones(texto_docx(original), final)
        informe = verificar_texto(
            final, self.contexto(doc["caso_id"]), self.corpus, self.ctx.reloj.hoy()
        )
        cambios["estado_verificacion_final"] = informe.estado
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE documentos SET final_ruta = ?, final_huella = ?, cambios_json = ?,"
                " estado = 'radicado' WHERE id = ?",
                (str(destino), huella_archivo(destino), json_canonico(cambios), documento_id),
            )
            self.ctx.auditar(
                "DOCUMENTO_FINAL",
                "documento",
                documento_id,
                {"cambios": cambios["cambios"], "por_tipo": cambios["por_tipo"]},
            )
            for tipo, cantidad in cambios["por_tipo"].items():
                if tipo in ("cifras", "fechas", "citas", "concordancia", "nombres"):
                    self.ctx.registrar_calidad(
                        "documentos",
                        "correccion_abogado",
                        f"{doc['plantilla']}: el abogado corrigió {cantidad} fragmento(s) de "
                        f"{tipo}.",
                        severidad="alta" if tipo in ("cifras", "fechas") else "media",
                        caso_id=doc["caso_id"],
                        documento_id=documento_id,
                        datos={"tipo": tipo, "cantidad": cantidad},
                    )
        return cambios
