"""Clientes y seguimiento: ningún cliente pasa más de `frecuencia_contacto_dias` (7 por
defecto) sin saber de su caso, y todo lo dicho y prometido queda escrito.

El mensaje de estado para el cliente se arma con datos exactos del gestor de casos y una
plantilla fija en lenguaje sencillo: cero tokens y cero riesgo de que una IA invente un dato.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from app.gestor.casos.catalogo import Catalogo
from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado
from app.gestor.nucleo.fechas import fecha_larga
from app.gestor.plataforma.bd import transaccion
from app.gestor.plataforma.contexto import Contexto

CANALES = ("telefono", "whatsapp", "correo", "presencial", "videollamada", "mensaje")
TIPOS_DOCUMENTO = ("CC", "CE", "TI", "RC", "PA", "NIT", "PPT")

TIPOS_ACTUACION_SENCILLOS = {
    "ADMISION": "el juzgado admitió la demanda",
    "INADMISION": "el juzgado pidió corregir la demanda",
    "MANDAMIENTO_PAGO": "el juzgado ordenó el pago (mandamiento de pago)",
    "AUDIENCIA": "el juzgado fijó una audiencia",
    "SENTENCIA": "el juzgado dictó sentencia",
    "REQUERIMIENTO": "el juzgado pidió algo que debemos responder",
    "TRASLADO": "el juzgado corrió traslado de un escrito",
    "LIQUIDACION_CREDITO": "se presentó o aprobó la liquidación de la deuda",
    "AUTO": "el juzgado expidió un auto",
    "OTRO": "hubo una actuación en el expediente",
}


@dataclass(frozen=True)
class EstadoContacto:
    cliente_id: int
    nombre: str
    dias_sin_contacto: int | None
    frecuencia: int
    nivel: str  # verde | amarillo | rojo | sin_contacto
    ultimo_contacto: str | None
    compromisos_vencidos: int


def nivel_contacto(dias: int | None, frecuencia: int) -> str:
    """Rojo: superó la frecuencia; amarillo: a dos días o menos de superarla; verde: al día."""
    if dias is None:
        return "sin_contacto"
    if dias > frecuencia:
        return "rojo"
    if dias >= frecuencia - 2:
        return "amarillo"
    return "verde"


class ServicioClientes:
    def __init__(self, ctx: Contexto, catalogo: Catalogo) -> None:
        self.ctx = ctx
        self.catalogo = catalogo

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    def crear(
        self,
        nombre: str,
        documento_numero: str | None = None,
        *,
        documento_tipo: str = "CC",
        tipo_persona: str = "natural",
        genero: str = "X",
        telefono: str | None = None,
        correo: str | None = None,
        direccion: str | None = None,
        ciudad: str | None = None,
        condicion_especial: str | None = None,
        canal_preferido: str = "telefono",
        autoriza_datos: bool = False,
        frecuencia_contacto_dias: int | None = None,
    ) -> int:
        """Crea el cliente. Sin autorización de datos (Ley 1581 de 2012) queda advertido."""
        if not nombre.strip():
            raise DatoInvalido("El cliente necesita un nombre.")
        if documento_tipo not in TIPOS_DOCUMENTO:
            raise DatoInvalido(f"Tipo de documento: {', '.join(TIPOS_DOCUMENTO)}.")
        if canal_preferido not in CANALES:
            raise DatoInvalido(f"Canal: {', '.join(CANALES)}.")
        if genero not in ("F", "M", "X"):
            raise DatoInvalido("Género: F, M o X.")
        if correo and "@" not in correo:
            raise DatoInvalido("El correo no parece válido.")
        documento = (
            documento_numero.replace(".", "").replace(" ", "") if documento_numero else None
        )
        frecuencia = frecuencia_contacto_dias or int(
            self.ctx.config.valor("clientes", "dias_maximos_sin_contacto", 7)
        )
        with transaccion(self._bd):
            if documento:
                repetido = self._bd.execute(
                    "SELECT id FROM clientes WHERE despacho_id = ? AND documento_tipo = ? AND"
                    " documento_numero = ?",
                    (self.ctx.despacho_id, documento_tipo, documento),
                ).fetchone()
                if repetido:
                    raise DatoInvalido(f"Ya existe un cliente con {documento_tipo} {documento}.")
            cursor = self._bd.execute(
                "INSERT INTO clientes (despacho_id, tipo_persona, nombre, documento_tipo,"
                " documento_numero, genero, telefono, correo, direccion, ciudad,"
                " condicion_especial, autorizacion_datos_fecha, canal_preferido,"
                " frecuencia_contacto_dias, creado_en) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    self.ctx.despacho_id,
                    tipo_persona,
                    nombre.strip(),
                    documento_tipo,
                    documento,
                    genero,
                    telefono,
                    correo,
                    direccion,
                    ciudad,
                    condicion_especial,
                    self.ctx.reloj.hoy().isoformat() if autoriza_datos else None,
                    canal_preferido,
                    frecuencia,
                    self.ctx.ahora_iso(),
                ),
            )
            cliente_id = int(cursor.lastrowid)
            self.ctx.auditar("CREAR", "cliente", cliente_id)
            if not autoriza_datos:
                self.ctx.publicar(
                    "alerta",
                    {
                        "nivel": "advertencia",
                        "titulo": "Autorización de datos pendiente",
                        "cuerpo": f"Falta la autorización de tratamiento de datos de {nombre} "
                        "(Ley 1581 de 2012).",
                    },
                )
        return cliente_id

    def obtener(self, cliente_id: int) -> dict[str, Any]:
        fila = self._bd.execute(
            "SELECT * FROM clientes WHERE id = ? AND despacho_id = ?",
            (cliente_id, self.ctx.despacho_id),
        ).fetchone()
        if fila is None:
            raise NoEncontrado(f"No existe el cliente {cliente_id}.")
        self.ctx.auditar("ACCESO", "cliente", cliente_id)
        return dict(fila) | {
            "casos": [
                dict(c)
                for c in self._bd.execute(
                    "SELECT id, codigo, titulo, etapa, estado FROM casos WHERE cliente_id = ?",
                    (cliente_id,),
                )
            ],
            "contactos": [
                dict(c)
                for c in self._bd.execute(
                    "SELECT * FROM contactos WHERE cliente_id = ? ORDER BY fecha_hora DESC",
                    (cliente_id,),
                )
            ],
            "compromisos": [
                dict(c)
                for c in self._bd.execute(
                    "SELECT * FROM compromisos WHERE cliente_id = ? ORDER BY estado, vence",
                    (cliente_id,),
                )
            ],
        }

    def trazabilidad(self, cliente_id: int) -> list[dict[str, Any]]:
        """Todo lo que pasó con el cliente, en orden: contactos, compromisos, documentos
        enviados al abogado, actuaciones y eventos de calidad de sus casos."""
        self.obtener(cliente_id)
        consultas = (
            (
                "contacto",
                "SELECT fecha_hora AS fecha, canal || ' · ' || sentido AS detalle,"
                " resumen AS texto, caso_id FROM contactos WHERE cliente_id = ?",
            ),
            (
                "compromiso",
                "SELECT COALESCE(cumplido_en, creado_en) AS fecha, responsable || "
                "' · ' || estado AS detalle, descripcion AS texto, caso_id FROM compromisos"
                " WHERE cliente_id = ?",
            ),
            (
                "documento",
                "SELECT d.creado_en AS fecha, 'v' || d.version || ' · ' || d.estado"
                " AS detalle, d.titulo AS texto, d.caso_id FROM documentos d JOIN casos c ON"
                " c.id = d.caso_id WHERE c.cliente_id = ?",
            ),
            (
                "envio",
                "SELECT e.creado_en AS fecha, e.modo || ' · ' || e.estado AS detalle,"
                " 'Borrador entregado al abogado' AS texto, e.caso_id FROM envios_abogado e JOIN"
                " casos c ON c.id = e.caso_id WHERE c.cliente_id = ?",
            ),
            (
                "actuacion",
                "SELECT a.fecha AS fecha, a.origen || ' · ' || a.estado AS detalle,"
                " a.descripcion AS texto, a.caso_id FROM actuaciones a JOIN casos c ON c.id ="
                " a.caso_id WHERE c.cliente_id = ? AND a.estado != 'descartada'",
            ),
            (
                "calidad",
                "SELECT creado_en AS fecha, severidad || ' · ' || estado AS detalle,"
                " descripcion AS texto, caso_id FROM calidad_eventos WHERE cliente_id = ? OR"
                " caso_id IN (SELECT id FROM casos WHERE cliente_id = ?)",
            ),
        )
        eventos = []
        for tipo, sql in consultas:
            argumentos = (cliente_id,) * sql.count("?")
            eventos += [dict(f) | {"tipo": tipo} for f in self._bd.execute(sql, argumentos)]
        return sorted(eventos, key=lambda e: str(e["fecha"]), reverse=True)

    def listar(self, texto: str = "") -> list[dict[str, Any]]:
        sql = "SELECT * FROM clientes WHERE despacho_id = ?"
        args: list[Any] = [self.ctx.despacho_id]
        if texto:
            sql += " AND (nombre LIKE ? OR documento_numero LIKE ?)"
            args += [f"%{texto}%", f"%{texto}%"]
        return [dict(f) for f in self._bd.execute(sql + " ORDER BY nombre", args)]

    def registrar_contacto(
        self,
        cliente_id: int,
        canal: str,
        resumen: str,
        *,
        sentido: str = "saliente",
        lo_informado: str = "",
        caso_id: int | None = None,
        fecha_hora: datetime | None = None,
        compromisos: list[tuple[str, str, date | None]] | None = None,
        calificacion: int | None = None,
        horas_respuesta: int | None = None,
        falla: str = "",
    ) -> int:
        """Registra qué se habló y qué se prometió. `compromisos`: (descripción,
        responsable 'despacho'|'cliente', vence).

        Control de calidad: `calificacion` (1 a 5, la que dio el cliente), `horas_respuesta`
        (cuánto tardó el despacho en responder una solicitud entrante) y `falla` (lo que salió
        mal, en palabras del abogado). Una falla, una calificación de 2 o menos o una respuesta
        tardía generan un evento de calidad para el análisis de causa raíz."""
        if calificacion is not None and not 1 <= calificacion <= 5:
            raise DatoInvalido("La calificación va de 1 a 5.")
        if horas_respuesta is not None and horas_respuesta < 0:
            raise DatoInvalido("Las horas de respuesta no pueden ser negativas.")
        if canal not in CANALES:
            raise DatoInvalido(f"Canal: {', '.join(CANALES)}.")
        if sentido not in ("entrante", "saliente"):
            raise DatoInvalido("Sentido: entrante o saliente.")
        if not resumen.strip():
            raise DatoInvalido("Escriba un resumen de lo conversado.")
        self.obtener(cliente_id)
        momento = (fecha_hora or self.ctx.reloj.ahora()).isoformat(timespec="minutes")
        with transaccion(self._bd):
            cursor = self._bd.execute(
                "INSERT INTO contactos (cliente_id, caso_id, fecha_hora, canal, sentido, resumen,"
                " lo_informado, usuario_id, creado_en, calificacion, horas_respuesta, falla)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    cliente_id,
                    caso_id,
                    momento,
                    canal,
                    sentido,
                    resumen.strip(),
                    lo_informado.strip(),
                    self.ctx.usuario_id,
                    self.ctx.ahora_iso(),
                    calificacion,
                    horas_respuesta,
                    falla.strip()[:500],
                ),
            )
            contacto_id = int(cursor.lastrowid)
            limite = int(self.ctx.config.valor("calidad", "horas_respuesta_maximas", 48))
            motivos = []
            if falla.strip():
                motivos.append(f"Falla reportada: {falla.strip()[:300]}")
            if calificacion is not None and calificacion <= 2:
                motivos.append(f"Calificación del cliente: {calificacion}/5")
            if horas_respuesta is not None and horas_respuesta > limite:
                motivos.append(f"Respuesta en {horas_respuesta} h (máximo {limite} h)")
            if motivos:
                self.ctx.registrar_calidad(
                    "clientes",
                    "atencion_cliente",
                    " · ".join(motivos),
                    severidad="alta" if calificacion == 1 or falla.strip() else "media",
                    caso_id=caso_id,
                    cliente_id=cliente_id,
                    datos={"contacto": contacto_id, "canal": canal},
                )
            for descripcion, responsable, vence in compromisos or []:
                self.agregar_compromiso(
                    cliente_id, descripcion, responsable, vence, caso_id, contacto_id
                )
            self.ctx.auditar("CONTACTO", "cliente", cliente_id, {"canal": canal})
        return contacto_id

    def agregar_compromiso(
        self,
        cliente_id: int,
        descripcion: str,
        responsable: str,
        vence: date | None = None,
        caso_id: int | None = None,
        contacto_id: int | None = None,
    ) -> int:
        if responsable not in ("despacho", "cliente"):
            raise DatoInvalido("Responsable: despacho o cliente.")
        if not descripcion.strip():
            raise DatoInvalido("Describa el compromiso.")
        with transaccion(self._bd):
            cursor = self._bd.execute(
                "INSERT INTO compromisos (cliente_id, caso_id, contacto_id, descripcion,"
                " responsable, vence, creado_en) VALUES (?,?,?,?,?,?,?)",
                (
                    cliente_id,
                    caso_id,
                    contacto_id,
                    descripcion.strip(),
                    responsable,
                    vence.isoformat() if vence else None,
                    self.ctx.ahora_iso(),
                ),
            )
        return int(cursor.lastrowid)

    def cumplir_compromiso(self, compromiso_id: int) -> None:
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE compromisos SET estado = 'cumplido', cumplido_en = ? WHERE id = ?",
                (self.ctx.ahora_iso(), compromiso_id),
            )

    def seguimiento(self) -> list[EstadoContacto]:
        """Clientes con caso abierto ordenados por urgencia de contacto."""
        hoy = self.ctx.reloj.hoy()
        filas = self._bd.execute(
            "SELECT cl.id, cl.nombre, cl.frecuencia_contacto_dias AS frecuencia,"
            " (SELECT MAX(fecha_hora) FROM contactos WHERE cliente_id = cl.id) AS ultimo,"
            " (SELECT COUNT(*) FROM compromisos WHERE cliente_id = cl.id AND estado = 'pendiente'"
            "   AND vence IS NOT NULL AND vence < ?) AS vencidos"
            " FROM clientes cl WHERE cl.despacho_id = ? AND EXISTS ("
            "   SELECT 1 FROM casos WHERE cliente_id = cl.id AND estado = 'abierto')",
            (hoy.isoformat(), self.ctx.despacho_id),
        ).fetchall()
        estados = []
        for f in filas:
            dias = (
                None if f["ultimo"] is None else (hoy - date.fromisoformat(f["ultimo"][:10])).days
            )
            estados.append(
                EstadoContacto(
                    cliente_id=f["id"],
                    nombre=f["nombre"],
                    dias_sin_contacto=dias,
                    frecuencia=f["frecuencia"],
                    nivel=nivel_contacto(dias, f["frecuencia"]),
                    ultimo_contacto=f["ultimo"],
                    compromisos_vencidos=f["vencidos"],
                )
            )
        orden = {"sin_contacto": 0, "rojo": 1, "amarillo": 2, "verde": 3}
        return sorted(estados, key=lambda e: (orden[e.nivel], -(e.dias_sin_contacto or 0)))

    def mensaje_estado(self, caso_id: int) -> str:
        """Mensaje en lenguaje sencillo con datos exactos del caso (para copiar y enviar)."""
        caso = self._bd.execute(
            "SELECT c.*, cl.nombre AS cliente, cl.genero FROM casos c JOIN clientes cl"
            " ON cl.id = c.cliente_id WHERE c.id = ?",
            (caso_id,),
        ).fetchone()
        if caso is None:
            raise NoEncontrado("El caso no existe.")
        proceso = self.catalogo.proceso(caso["tipo_proceso"])
        etapa = proceso.etapa(caso["etapa"]).nombre
        ultima = self._bd.execute(
            "SELECT fecha, tipo FROM actuaciones WHERE caso_id = ? AND estado != 'descartada'"
            " ORDER BY fecha DESC, id DESC LIMIT 1",
            (caso_id,),
        ).fetchone()
        proximo = self._bd.execute(
            "SELECT descripcion, vencimiento FROM terminos WHERE caso_id = ? AND estado = "
            "'abierto' AND vencimiento >= ? ORDER BY vencimiento LIMIT 1",
            (caso_id, self.ctx.reloj.hoy().isoformat()),
        ).fetchone()
        pendientes = self._bd.execute(
            "SELECT descripcion, vence FROM compromisos WHERE caso_id = ? AND responsable = "
            "'cliente' AND estado = 'pendiente' ORDER BY vence",
            (caso_id,),
        ).fetchall()
        saludo = {"F": "Estimada", "M": "Estimado"}.get(caso["genero"], "Cordial saludo,")
        nombre = caso["cliente"].split()[0] if caso["genero"] in ("F", "M") else caso["cliente"]
        lineas = [
            f"{saludo} {nombre}:" if caso["genero"] in ("F", "M") else saludo,
            "",
            f"Le informamos el estado de su proceso ({proceso.nombre}, caso {caso['codigo']}).",
            f"• Etapa actual: {etapa}.",
        ]
        if caso["radicado"]:
            lineas.append(f"• Radicado: {caso['radicado']}.")
        if ultima:
            texto = TIPOS_ACTUACION_SENCILLOS.get(
                ultima["tipo"], TIPOS_ACTUACION_SENCILLOS["OTRO"]
            )
            cuando = fecha_larga(date.fromisoformat(ultima["fecha"]))
            lineas.append(f"• Última novedad ({cuando}): {texto}.")
        else:
            lineas.append("• Todavía no hay actuaciones nuevas del juzgado.")
        if proximo:
            lineas.append(
                f"• Próxima fecha importante: {proximo['descripcion'].lower()}, a más "
                f"tardar el {fecha_larga(date.fromisoformat(proximo['vencimiento']))}."
            )
        if pendientes:
            lineas.append("• Lo que necesitamos de usted:")
            for p in pendientes:
                plazo = (
                    f" (antes del {fecha_larga(date.fromisoformat(p['vence']))})"
                    if p["vence"]
                    else ""
                )
                lineas.append(f"   – {p['descripcion']}{plazo}.")
        lineas += [
            "",
            "Cualquier duda, estamos atentos.",
            self.ctx.config.valor("despacho", "nombre", "Bastium"),
        ]
        return "\n".join(lineas)
