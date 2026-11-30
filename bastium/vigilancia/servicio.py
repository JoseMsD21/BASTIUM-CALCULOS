"""Flujo de vigilancia: novedad → actuación propuesta → término provisional → análisis →
borrador verificado → aviso inmediato al responsable.

Costo en tokens por radicado sin novedades: cero (solo se compara la fecha de la última
actuación). Con novedad: clasificación por reglas (cero) y, si hay IA, un análisis de nivel
medio y la revisión del borrador por un segundo modelo.

Términos: el portal no informa la fecha de notificación. Se calcula un término PROVISIONAL
suponiendo notificación por estado al día hábil siguiente al auto (CGP, art. 295) para que el
abogado tenga la fecha más temprana posible; al confirmar la notificación real (puerta G3)
se anulan los provisionales y nacen los definitivos.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from bastium.agentes.enrutador import Enrutador, SinIA
from bastium.agentes.tareas import CLASIFICAR_ACTUACION
from bastium.casos.servicio import ServicioCasos
from bastium.conocimiento.corpus import extraer_texto
from bastium.conocimiento.servicio import ServicioConocimiento
from bastium.documentos.plantillas_base import PLANTILLAS
from bastium.documentos.servicio import ServicioDocumentos
from bastium.nucleo.calendario import PerfilCalendario
from bastium.nucleo.errores import BastiumError, DatoInvalido
from bastium.nucleo.letras import fecha_larga
from bastium.plataforma.contexto import Contexto
from bastium.vigilancia import carpeta as carpeta_vigilada
from bastium.vigilancia.clasificador import Clasificacion, clasificar
from bastium.vigilancia.notificador import Aviso, Notificador
from bastium.vigilancia.rama_judicial import ClienteRamaJudicial

registro = logging.getLogger("bastium.vigilancia")
MAX_ERRORES = 3
DOCUMENTO_POR_TIPO = {"REQUERIMIENTO": "memorial_impulso", "TRASLADO": "memorial_impulso",
                      "LIQUIDACION_CREDITO": "liquidacion_credito"}
TIPOS_VALIDOS = {"ADMISION", "INADMISION", "RECHAZO", "MANDAMIENTO_PAGO", "AUDIENCIA",
                 "SENTENCIA", "REQUERIMIENTO", "TRASLADO", "LIQUIDACION_CREDITO", "AUTO",
                 "NOTIFICACION", "OTRO"}


class ServicioVigilancia:
    def __init__(self, ctx: Contexto, casos: ServicioCasos, notificador: Notificador,
                 rama: ClienteRamaJudicial | None = None,
                 conocimiento: ServicioConocimiento | None = None,
                 documentos: ServicioDocumentos | None = None,
                 enrutador: Enrutador | None = None) -> None:
        self.ctx = ctx
        self.casos = casos
        self.notificador = notificador
        self.rama = rama or ClienteRamaJudicial()
        self.conocimiento = conocimiento
        self.documentos = documentos
        self.enrutador = enrutador

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    # ── Ciclo ────────────────────────────────────────────────────────────────────────────
    def revisar_todo(self) -> dict[str, int]:
        resumen = {"revisadas": 0, "novedades": 0, "errores": 0}
        for v in self._bd.execute("SELECT * FROM vigilancias WHERE activa = 1").fetchall():
            resumen["revisadas"] += 1
            try:
                if v["fuente"] == "rama_judicial":
                    resumen["novedades"] += self.revisar_rama(v)
                else:
                    resumen["novedades"] += self.revisar_carpeta(v)
                self._bd.execute("UPDATE vigilancias SET errores_consecutivos = 0 WHERE id = ?",
                                 (v["id"],))
            except (BastiumError, OSError) as exc:
                resumen["errores"] += 1
                self._registrar_error(v, exc)
        resumen["alertas_terminos"] = self.alertar_terminos()
        return resumen

    def _registrar_error(self, v: sqlite3.Row, exc: Exception) -> None:
        errores = v["errores_consecutivos"] + 1
        self._bd.execute("UPDATE vigilancias SET errores_consecutivos = ?, ultima_consulta = ? "
                         "WHERE id = ?", (errores, self.ctx.ahora_iso(), v["id"]))
        registro.warning("Vigilancia %s falló: %s", v["id"], exc)
        if errores == MAX_ERRORES:
            codigo = self._codigo(v["caso_id"])
            self.notificador.avisar(Aviso(
                "advertencia", "Vigilancia sin respuesta",
                f"La fuente «{v['fuente']}» del caso {codigo} falló {errores} veces seguidas "
                f"({exc}). Revise el expediente manualmente mientras se restablece.",
                v["caso_id"], codigo))

    def _codigo(self, caso_id: int) -> str:
        fila = self._bd.execute("SELECT codigo FROM casos WHERE id = ?", (caso_id,)).fetchone()
        return fila["codigo"] if fila else str(caso_id)

    # ── Rama Judicial ────────────────────────────────────────────────────────────────────
    def revisar_rama(self, v: sqlite3.Row) -> int:
        procesos = [p for p in self.rama.consultar(v["parametro"]) if p.radicado == v["parametro"]]
        if not procesos:
            raise DatoInvalido(f"El portal no devolvió el radicado {v['parametro']}.")
        proceso = procesos[0]
        ultima = proceso.fecha_ultima_actuacion.isoformat() if proceso.fecha_ultima_actuacion \
            else None
        if v["ultima_fecha_actuacion"] and ultima == v["ultima_fecha_actuacion"]:
            self._bd.execute("UPDATE vigilancias SET ultima_consulta = ? WHERE id = ?",
                             (self.ctx.ahora_iso(), v["id"]))
            return 0
        primera_vez = v["ultima_fecha_actuacion"] is None
        desde = date.fromisoformat(v["ultima_fecha_actuacion"]) if not primera_vez else None
        nuevas = 0
        for act in sorted(self.rama.actuaciones(proceso.id_proceso), key=lambda a: a.fecha):
            if desde and act.fecha < desde:
                continue
            _, es_nueva = self.procesar_novedad(
                v["caso_id"], act.fecha, act.actuacion, act.anotacion, "rama_judicial",
                act.id_externo, avisar=not primera_vez)
            nuevas += int(es_nueva)
        self._bd.execute(
            "UPDATE vigilancias SET id_externo = ?, ultima_fecha_actuacion = ?,"
            " ultima_consulta = ? WHERE id = ?",
            (proceso.id_proceso, ultima, self.ctx.ahora_iso(), v["id"]))
        if primera_vez and nuevas:
            codigo = self._codigo(v["caso_id"])
            self.notificador.avisar(Aviso(
                "informativa", "Historial del expediente importado",
                f"Se importaron {nuevas} actuaciones del portal para el caso {codigo}. Revíselas "
                "y confirme las que abren términos.", v["caso_id"], codigo))
        return nuevas if not primera_vez else 0

    # ── Carpeta del expediente ───────────────────────────────────────────────────────────
    def revisar_carpeta(self, v: sqlite3.Row) -> int:
        caso = self._bd.execute("SELECT codigo FROM casos WHERE id = ?",
                                (v["caso_id"],)).fetchone()
        carpeta_caso = self.ctx.config.carpeta_casos / caso["codigo"]
        estado = carpeta_caso / ".vigilancia_carpeta.json"
        anterior = json.loads(estado.read_text(encoding="utf-8")) if estado.exists() else {}
        primera_vez = not estado.exists()
        nuevos, actual = carpeta_vigilada.revisar(Path(v["parametro"]), carpeta_caso, anterior)
        estado.parent.mkdir(parents=True, exist_ok=True)
        estado.write_text(carpeta_vigilada.a_texto(actual), encoding="utf-8")
        hoy = self.ctx.reloj.hoy()
        for archivo in nuevos:
            try:
                contenido = extraer_texto(archivo.copia)[:3000]
            except (DatoInvalido, OSError, KeyError):
                contenido = ""
            self.procesar_novedad(v["caso_id"], hoy, f"Documento en el expediente: "
                                  f"{archivo.relativo}", contenido, "carpeta",
                                  f"{archivo.relativo}:{archivo.huella[:16]}",
                                  avisar=not primera_vez)
        self._bd.execute("UPDATE vigilancias SET ultima_consulta = ?, ultima_huella = ? "
                         "WHERE id = ?", (self.ctx.ahora_iso(), carpeta_vigilada.a_texto(
                             actual)[:64], v["id"]))
        return 0 if primera_vez else len(nuevos)

    # ── Novedad ──────────────────────────────────────────────────────────────────────────
    def _clasificar(self, descripcion: str, anotacion: str, caso_id: int) -> Clasificacion:
        c = clasificar(descripcion, anotacion)
        if c.tipo != "OTRO" or self.enrutador is None:
            return c
        try:
            datos, r = self.enrutador.ejecutar_json(
                CLASIFICAR_ACTUACION, f"{descripcion}\n{anotacion}", _validar_clasificacion,
                caso_id=caso_id)
        except SinIA:
            return c
        return Clasificacion(datos["tipo"], "advertencia" if datos.get("requiere_accion")
                             else "informativa", c.dias_en_texto, f"ia:{r.modelo}")

    def procesar_novedad(self, caso_id: int, fecha: date, descripcion: str, anotacion: str,
                         origen: str, id_externo: str | None, *, avisar: bool = True
                         ) -> tuple[int, bool]:
        c = self._clasificar(descripcion, anotacion, caso_id)
        actuacion_id, nueva = self.casos.registrar_actuacion(
            caso_id, fecha, c.tipo, descripcion, anotacion, origen, id_externo,
            {"tipo": c.tipo, "urgencia": c.urgencia, "regla": c.regla,
             "dias_en_texto": c.dias_en_texto})
        if not nueva or not avisar:
            return actuacion_id, nueva
        terminos = self._terminos_provisionales(caso_id, actuacion_id, fecha, c)
        paquete = self.casos.paquete_para_conocimiento(caso_id)
        analisis = None
        if self.conocimiento is not None:
            nombres = tuple(p["nombre"] for p in paquete["partes"])
            analisis = self.conocimiento.analizar_actuacion(
                paquete, {"fecha": fecha, "tipo": c.tipo, "descripcion": descripcion,
                          "anotacion": anotacion}, caso_id, nombres)
        borrador = self._borrador(caso_id, c, analisis)
        self._avisar(caso_id, fecha, descripcion, anotacion, c, terminos, analisis, borrador)
        return actuacion_id, nueva

    def _terminos_provisionales(self, caso_id: int, actuacion_id: int, fecha: date,
                                c: Clasificacion) -> list[dict[str, Any]]:
        caso = self._bd.execute("SELECT perfil_calendario FROM casos WHERE id = ?",
                                (caso_id,)).fetchone()
        perfil = PerfilCalendario(caso["perfil_calendario"])
        notificacion = self.casos.calendario.siguiente_habil(fecha + timedelta(days=1), perfil)
        sugeridos = self.casos.terminos_sugeridos(caso_id, c.tipo, notificacion)
        if not sugeridos and c.dias_en_texto:
            sugeridos = [(f"Término fijado en la actuación ({c.tipo.lower()})", c.dias_en_texto,
                          "dias", "Según la providencia",
                          self.casos.calendario.sumar_dias(notificacion, c.dias_en_texto,
                                                           perfil))]
        creados = []
        for descripcion, cantidad, unidad, norma, _ in sugeridos:
            tid = self.casos.crear_termino(caso_id, f"{descripcion} (provisional)", notificacion,
                                           cantidad, unidad, norma, actuacion_id, provisional=True)
            fila = self._bd.execute("SELECT * FROM terminos WHERE id = ?", (tid,)).fetchone()
            creados.append(dict(fila))
        return creados

    def _borrador(self, caso_id: int, c: Clasificacion, analisis: dict[str, Any] | None
                  ) -> dict[str, Any] | None:
        if self.documentos is None:
            return None
        clave = (analisis or {}).get("documento_sugerido") or DOCUMENTO_POR_TIPO.get(c.tipo)
        if clave not in PLANTILLAS:
            return None
        extras = {}
        if analisis and clave == "memorial_impulso":
            extras["solicitud"] = analisis.get("que_pide", "")
        try:
            return self.documentos.generar(caso_id, clave, extras)
        except BastiumError as exc:
            return {"error": exc.mensaje, "clave": clave}

    def _avisar(self, caso_id: int, fecha: date, descripcion: str, anotacion: str,
                c: Clasificacion, terminos: list[dict[str, Any]],
                analisis: dict[str, Any] | None, borrador: dict[str, Any] | None) -> None:
        codigo = self._codigo(caso_id)
        lineas = [f"Actuación del {fecha_larga(fecha)}: {descripcion}."]
        if anotacion:
            lineas.append(f"Anotación: {anotacion[:600]}")
        for t in terminos:
            vence_t = fecha_larga(date.fromisoformat(t["vencimiento"]))
            lineas.append(f"Vence (provisional): {vence_t} — {t['descripcion']} ({t['norma']}).")
        if terminos:
            lineas.append("Confirme la fecha real de notificación para fijar los términos "
                          "definitivos.")
        if analisis:
            lineas.append(f"Qué pide el juzgado: {analisis.get('que_pide', '')}")
            for i, paso in enumerate(analisis.get("pasos", []), 1):
                lineas.append(f"  {i}. {paso}")
            if analisis.get("citas_invalidas"):
                lineas.append("Atención: el análisis citó fuentes que no están en el corpus: "
                              + ", ".join(analisis["citas_invalidas"]))
        if borrador and "ruta" in borrador:
            lineas.append(f"Borrador listo ({borrador['estado'].replace('_', ' ')}): "
                          f"{borrador['ruta']}")
        elif borrador and "error" in borrador:
            lineas.append(f"No se generó el borrador: {borrador['error']}")
        vence = min((t["vencimiento"] for t in terminos), default="")
        externo = f"Bastium · {codigo}: nueva actuación ({c.tipo.lower().replace('_', ' ')})"
        if vence:
            externo += f", vence {vence} (provisional)"
        self.notificador.avisar(Aviso(
            "urgente" if c.urgencia == "urgente" or terminos else c.urgencia,
            f"Nueva actuación en {codigo}: {c.tipo.replace('_', ' ').lower()}",
            "\n".join(lineas), caso_id, codigo, f"/casos/{caso_id}", externo))

    # ── Términos ────────────────────────────────────────────────────────────────────────
    def alertar_terminos(self) -> int:
        """Un aviso diario por término en rojo (2 días hábiles o menos) o vencido."""
        hoy = self.ctx.reloj.hoy().isoformat()
        enviados = 0
        for t in self.casos.terminos(solo_abiertos=True):
            if t["semaforo"] not in ("rojo", "vencido"):
                continue
            titulo = f"Término por vencer en {t['codigo']}: {t['descripcion']}"
            ya = self._bd.execute("SELECT 1 FROM notificaciones WHERE titulo = ? AND "
                                  "creado_en >= ?", (titulo, hoy)).fetchone()
            if ya:
                continue
            restantes = t["dias_habiles_restantes"]
            cuando = "VENCIDO" if restantes < 0 else f"quedan {restantes} días hábiles"
            self.notificador.avisar(Aviso(
                "urgente", titulo,
                f"Vence el {fecha_larga(date.fromisoformat(t['vencimiento']))} ({cuando}). "
                f"Norma: {t['norma']}.", t["caso_id"], t["codigo"], f"/casos/{t['caso_id']}",
                f"Bastium · {t['codigo']}: término vence {t['vencimiento']} ({cuando})"))
            enviados += 1
        return enviados


def _validar_clasificacion(datos: Any) -> dict[str, Any]:
    if not isinstance(datos, dict) or datos.get("tipo") not in TIPOS_VALIDOS:
        raise ValueError("Tipo de actuación inválido.")
    return datos
