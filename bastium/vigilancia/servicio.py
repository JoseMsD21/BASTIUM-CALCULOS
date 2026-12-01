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
import re
import sqlite3
import zipfile
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from bastium.agentes.enrutador import Enrutador, SinIA
from bastium.agentes.tareas import CLASIFICAR_ACTUACION
from bastium.casos.servicio import ServicioCasos
from bastium.conocimiento.corpus import extraer_texto
from bastium.conocimiento.servicio import ServicioConocimiento
from bastium.documentos.servicio import ServicioDocumentos
from bastium.nucleo.calendario import PerfilCalendario
from bastium.nucleo.errores import BastiumError, DatoInvalido
from bastium.nucleo.huella import huella_bytes, huella_texto
from bastium.nucleo.letras import fecha_larga
from bastium.plataforma.contexto import Contexto
from bastium.vigilancia import carpeta as carpeta_vigilada
from bastium.vigilancia import importador
from bastium.vigilancia.buzon import Buzon, cargar_estado, desde_por_defecto, guardar_estado
from bastium.vigilancia.clasificador import Clasificacion, clasificar
from bastium.vigilancia.notificador import Aviso, Notificador
from bastium.vigilancia.enlace_web import (
    ClienteWeb,
    InstantaneaWeb,
    RespuestaWeb,
    analizar_pagina,
    menciona_radicado,
)
from bastium.vigilancia.rama_judicial import ClienteRamaJudicial, proceso_vigente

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
                 enrutador: Enrutador | None = None, web: ClienteWeb | None = None,
                 buzon: Buzon | None = None) -> None:
        self.ctx = ctx
        self.web = web or ClienteWeb()
        self.buzon = buzon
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
        """Revisa cada fuente activa. Una fuente que falla seguido queda en pausa (circuito
        abierto) con espera creciente, sin frenar a las demás ni insistir contra un portal
        caído."""
        resumen = {"revisadas": 0, "novedades": 0, "errores": 0, "en_pausa": 0}
        ahora = self.ctx.ahora_iso()
        revisores = {"rama_judicial": self.revisar_rama, "carpeta": self.revisar_carpeta,
                     "enlace_web": self.revisar_enlace}
        for v in self._bd.execute("SELECT * FROM vigilancias WHERE activa = 1").fetchall():
            revisar = revisores.get(v["fuente"])
            if revisar is None:  # importación manual: no hay nada que consultar
                continue
            if v["circuito_abierto_hasta"] and v["circuito_abierto_hasta"] > ahora:
                resumen["en_pausa"] += 1
                continue
            resumen["revisadas"] += 1
            try:
                resumen["novedades"] += revisar(v)
                self._bd.execute("UPDATE vigilancias SET errores_consecutivos = 0,"
                                 " circuito_abierto_hasta = NULL WHERE id = ?", (v["id"],))
            except (BastiumError, OSError) as exc:
                resumen["errores"] += 1
                self._registrar_error(v, exc)
        if self.ctx.config.valor("buzon", "servidor"):
            try:
                resumen["novedades"] += self.revisar_buzon()
            except (BastiumError, OSError) as exc:
                resumen["errores"] += 1
                registro.warning("Buzón judicial: %s", exc)
        resumen["alertas_terminos"] = self.alertar_terminos()
        return resumen

    def _registrar_error(self, v: sqlite3.Row, exc: Exception) -> None:
        errores = v["errores_consecutivos"] + 1
        pausa = None
        if errores >= MAX_ERRORES:
            horas = min(24, 2 ** (errores - MAX_ERRORES))
            pausa = (self.ctx.reloj.ahora() + timedelta(hours=horas)).isoformat(
                timespec="seconds")
        self._bd.execute("UPDATE vigilancias SET errores_consecutivos = ?, ultima_consulta = ?,"
                         " circuito_abierto_hasta = ? WHERE id = ?",
                         (errores, self.ctx.ahora_iso(), pausa, v["id"]))
        registro.warning("Vigilancia %s falló: %s", v["id"], exc)
        if errores == MAX_ERRORES:
            codigo = self._codigo(v["caso_id"])
            self.notificador.avisar(Aviso(
                "advertencia", "Vigilancia en pausa",
                f"La fuente «{v['fuente']}» del caso {codigo} falló {errores} veces seguidas "
                f"({exc}). Se reintentará más tarde; mientras tanto revise el expediente a mano "
                "o importe las actuaciones (Caso → Vigilancia → Importar).",
                v["caso_id"], codigo))
            self.ctx.registrar_calidad("vigilancia", "fuente_caida", str(exc)[:300],
                                       severidad="media", caso_id=v["caso_id"],
                                       datos={"fuente": v["fuente"]})

    def _codigo(self, caso_id: int) -> str:
        fila = self._bd.execute("SELECT codigo FROM casos WHERE id = ?", (caso_id,)).fetchone()
        return fila["codigo"] if fila else str(caso_id)

    # ── Rama Judicial ────────────────────────────────────────────────────────────────────
    def revisar_rama(self, v: sqlite3.Row) -> int:
        proceso = proceso_vigente(self.rama.consultar(v["parametro"]), v["parametro"])
        if proceso is None:
            raise DatoInvalido(f"El portal no devolvió el radicado {v['parametro']}.")
        ultima = proceso.fecha_ultima_actuacion.isoformat() if proceso.fecha_ultima_actuacion \
            else None
        if v["ultima_fecha_actuacion"] and ultima == v["ultima_fecha_actuacion"] \
                and v["id_externo"] == proceso.id_proceso:
            self._bd.execute("UPDATE vigilancias SET ultima_consulta = ? WHERE id = ?",
                             (self.ctx.ahora_iso(), v["id"]))
            return 0
        primera_vez = v["ultima_fecha_actuacion"] is None
        desde = date.fromisoformat(v["ultima_fecha_actuacion"]) if not primera_vez else None
        nuevas = 0
        for act in self.rama.actuaciones(proceso.id_proceso):  # ya vienen en orden
            if desde and act.fecha < desde:
                continue
            anotacion = act.anotacion
            if act.fecha_inicial and act.fecha_final:
                # El portal informa un término: se guarda como dato a contrastar, nunca como
                # término definitivo (el cálculo propio lo hace el calendario judicial).
                anotacion += (f" [Portal: término del {act.fecha_inicial.isoformat()} al "
                              f"{act.fecha_final.isoformat()}]")
            _, es_nueva = self.procesar_novedad(
                v["caso_id"], act.fecha, act.actuacion, anotacion.strip(), "rama_judicial",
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

    # ── Enlace web del expediente ────────────────────────────────────────────────────────
    def revisar_enlace(self, v: sqlite3.Row) -> int:
        respuesta = self.web.obtener(v["parametro"], v["etag"], v["ultima_modificacion"])
        if respuesta.estado == 304:
            self._bd.execute("UPDATE vigilancias SET ultima_consulta = ? WHERE id = ?",
                             (self.ctx.ahora_iso(), v["id"]))
            return 0
        caso = self._bd.execute("SELECT codigo, radicado FROM casos WHERE id = ?",
                                (v["caso_id"],)).fetchone()
        carpeta_caso = self.ctx.config.carpeta_casos / caso["codigo"]
        estado_ruta = carpeta_caso / f".vigilancia_web_{huella_texto(v['parametro'])[:10]}.json"
        anterior = json.loads(estado_ruta.read_text(encoding="utf-8")) \
            if estado_ruta.exists() else None
        es_documento = v["parametro"].lower().split("?")[0].endswith(".pdf")
        if es_documento:
            instantanea = InstantaneaWeb(huella_bytes(respuesta.contenido),
                                         {v["parametro"]: "Documento vigilado"})
        else:
            instantanea = analizar_pagina(respuesta.contenido, v["parametro"],
                                          respuesta.cabeceras)
        nuevos = [] if anterior is None else [
            (url, texto) for url, texto in instantanea.documentos.items()
            if url not in anterior.get("documentos", {})]
        if es_documento and anterior and anterior.get("huella") != instantanea.huella:
            nuevos = [(v["parametro"], "Documento vigilado (nueva versión)")]
        hoy = self.ctx.reloj.hoy()
        novedades = 0
        for url, texto in nuevos[:10]:
            fragmento = self._documento_web(url, caso, carpeta_caso, es_documento, respuesta)
            if fragmento is None:
                continue  # listado general donde no aparece el radicado del caso
            _, nueva = self.procesar_novedad(
                v["caso_id"], hoy, f"Documento publicado en el enlace del expediente: "
                f"{texto or url.rsplit('/', 1)[-1]}", fragmento, "enlace_web",
                f"web:{huella_texto(url)[:16]}")
            novedades += int(nueva)
        if anterior is not None and not nuevos and anterior.get("huella") != instantanea.huella:
            _, nueva = self.procesar_novedad(
                v["caso_id"], hoy, "La página del expediente cambió",
                f"Revise {v['parametro']}", "enlace_web",
                f"webpag:{instantanea.huella[:16]}")
            novedades += int(nueva)
        estado_ruta.parent.mkdir(parents=True, exist_ok=True)
        estado_ruta.write_text(json.dumps({"huella": instantanea.huella,
                                           "documentos": instantanea.documentos},
                                          ensure_ascii=False, sort_keys=True), encoding="utf-8")
        self._bd.execute(
            "UPDATE vigilancias SET etag = ?, ultima_modificacion = ?, ultima_huella = ?,"
            " ultima_consulta = ? WHERE id = ?",
            (respuesta.cabecera("etag"), respuesta.cabecera("last-modified"),
             instantanea.huella, self.ctx.ahora_iso(), v["id"]))
        return novedades

    def _documento_web(self, url: str, caso: sqlite3.Row, carpeta_caso: Path,
                       ya_descargado: bool, respuesta: RespuestaWeb) -> str | None:
        """Descarga el documento nuevo al expediente del caso y devuelve el fragmento útil.

        Con radicado: el documento solo cuenta si lo menciona (estados electrónicos)."""
        try:
            contenido = respuesta.contenido if ya_descargado else self.web.obtener(url).contenido
        except BastiumError as exc:
            return f"No se pudo descargar ({exc.mensaje}). Ábralo en: {url}"
        nombre = re.sub(r"[^\w.\-]+", "_", url.rsplit("/", 1)[-1].split("?")[0])[:80] \
            or "documento.pdf"
        destino = carpeta_caso / "expediente_web" / f"{huella_bytes(contenido)[:8]}_{nombre}"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(contenido)
        try:
            texto = extraer_texto(destino)
        except (DatoInvalido, OSError, KeyError, ValueError, zipfile.BadZipFile):
            texto = ""
        if caso["radicado"]:
            if not texto:
                return (f"Documento nuevo sin texto legible (posible escaneo). Verifique si "
                        f"corresponde al caso: {destino.name}")
            return menciona_radicado(texto, caso["radicado"])
        return texto[:1500] or f"Documento guardado en el expediente: {destino.name}"

    # ── Importación manual (portal caído o con CAPTCHA) ──────────────────────────────────
    def importar(self, caso_id: int, contenido: str) -> dict[str, int]:
        """Actuaciones copiadas o descargadas de la Consulta de Procesos. Las ya registradas
        (misma fecha y descripción, venga de donde venga) no se repiten."""
        actuaciones = importador.interpretar(contenido)
        caso = self._bd.execute("SELECT id FROM casos WHERE id = ?", (caso_id,)).fetchone()
        if caso is None:
            raise DatoInvalido("El caso no existe.")
        self._bd.execute("INSERT OR IGNORE INTO vigilancias (caso_id, fuente, parametro)"
                         " VALUES (?,?,?)", (caso_id, "importacion_manual", "manual"))
        reciente = self.ctx.reloj.hoy() - timedelta(days=30)
        resumen = {"leidas": len(actuaciones), "nuevas": 0, "repetidas": 0}
        for act in actuaciones:
            repetida = self._bd.execute(
                "SELECT 1 FROM actuaciones WHERE caso_id = ? AND fecha = ? AND descripcion = ?",
                (caso_id, act.fecha.isoformat(), act.actuacion.strip())).fetchone()
            if repetida:
                resumen["repetidas"] += 1
                continue
            _, nueva = self.procesar_novedad(caso_id, act.fecha, act.actuacion, act.anotacion,
                                             "importacion_manual", act.id_externo,
                                             avisar=act.fecha >= reciente)
            resumen["nuevas" if nueva else "repetidas"] += 1
        self.ctx.auditar("IMPORTAR_ACTUACIONES", "caso", caso_id, resumen)
        return resumen

    # ── Buzón judicial (correo de los juzgados) ──────────────────────────────────────────
    def revisar_buzon(self) -> int:
        conf = self.ctx.config.seccion("buzon")
        lector = self.buzon or Buzon(str(conf.get("servidor", "")), str(conf.get("usuario", "")),
                                     puerto=int(conf.get("puerto", 993)),
                                     carpeta=str(conf.get("carpeta", "INBOX")))
        ruta_estado = self.ctx.config.carpeta / "vigilancia" / "buzon.json"
        estado = cargar_estado(ruta_estado)
        hoy = self.ctx.reloj.hoy()
        correos, nuevo_estado = lector.leer(estado, desde_por_defecto(estado, hoy), hoy)
        novedades = 0
        for correo in correos:
            for radicado in correo.radicados:
                for caso in self._bd.execute(
                        "SELECT id, codigo FROM casos WHERE radicado = ? AND estado = 'abierto'",
                        (radicado,)).fetchall():
                    carpeta = self.ctx.config.carpeta_casos / caso["codigo"] / "correo"
                    carpeta.mkdir(parents=True, exist_ok=True)
                    eml = carpeta / f"{correo.fecha.isoformat()}_{correo.huella[:12]}.eml"
                    if not eml.exists():
                        eml.write_bytes(correo.crudo)
                    _, nueva = self.procesar_novedad(
                        caso["id"], correo.fecha, f"Correo del juzgado: {correo.asunto[:160]}",
                        f"De: {correo.remitente[:120]}. {correo.cuerpo[:1500]}", "correo",
                        f"eml:{correo.huella[:16]}")
                    novedades += int(nueva)
        guardar_estado(ruta_estado, nuevo_estado)
        return novedades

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
        if not clave:
            return None
        try:
            self.documentos.registro.obtener(clave)
        except BastiumError:
            return None
        extras = {}
        if analisis and clave == "memorial_impulso":
            extras["solicitud"] = analisis.get("que_pide", "")
        try:
            # Borrador aunque falten requisitos: el abogado ve qué falta en el informe.
            return self.documentos.generar(caso_id, clave, extras, forzar=True)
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
