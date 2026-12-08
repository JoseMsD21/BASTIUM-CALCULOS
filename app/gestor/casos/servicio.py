"""Casos de uso del gestor de casos. Cada método es una transacción con bitácora y eventos.

Flujo completo de un caso (lo que pidió el despacho):
1. `abrir_caso` + `registrar_relato`: el relato desordenado entra tal cual (queda guardado).
2. La extracción (`app.gestor.extraccion`) propone datos con evidencia literal; `aplicar_datos`
   los valida contra el catálogo.
3. `completitud` devuelve las preguntas que faltan, en orden.
4. Completo el caso: `calcular_plazos_sustantivos` (prescripción, caducidad) y `liquidar`.
5. `paquete_para_conocimiento` entrega hechos, fechas y obligaciones exactas al gestor de
   conocimiento antes de analizar; luego el automatizador genera los documentos de la etapa.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import asdict
from datetime import date
from typing import Any

from app.domain.radicado import RadicadoInvalido, parsear_radicado
from app.gestor.casos.catalogo import Catalogo, Proceso
from app.gestor.casos.dominio import (
    EstadoCaso,
    EstadoCompletitud,
    ParteResumen,
    faltantes,
    leer_fecha,
    normalizar_valor,
    puede_cambiar,
)
from app.gestor.motor import Abono, MotorCalculos, Partida, ProveedorParametros
from app.gestor.nucleo.calendario import CalendarioJudicial, PerfilCalendario, Vencimiento
from app.gestor.nucleo.dinero import a_decimal
from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado, ReglaIncumplida
from app.gestor.nucleo.huella import huella_contenido, json_canonico
from app.gestor.plataforma.bd import transaccion
from app.gestor.plataforma.contexto import Contexto

GENEROS = ("F", "M", "X")


def semaforo(dias_habiles_restantes: int) -> str:
    """Rojo: vence en 2 días hábiles o menos; amarillo: 5 o menos; verde: más; vencido."""
    if dias_habiles_restantes < 0:
        return "vencido"
    if dias_habiles_restantes <= 2:
        return "rojo"
    if dias_habiles_restantes <= 5:
        return "amarillo"
    return "verde"


class ServicioCasos:
    def __init__(
        self,
        ctx: Contexto,
        catalogo: Catalogo,
        calendario: CalendarioJudicial | None = None,
        motor: MotorCalculos | None = None,
    ) -> None:
        self.ctx = ctx
        self.catalogo = catalogo
        self.calendario = calendario or CalendarioJudicial()
        self.motor = motor or MotorCalculos()

    @property
    def _bd(self) -> sqlite3.Connection:
        return self.ctx.conexion

    # ── Lectura ────────────────────────────────────────────────────────────────────────
    def _fila_caso(self, caso_id: int) -> sqlite3.Row:
        fila = self._bd.execute(
            "SELECT * FROM casos WHERE id = ? AND despacho_id = ?", (caso_id, self.ctx.despacho_id)
        ).fetchone()
        if fila is None:
            raise NoEncontrado(f"No existe el caso {caso_id}.")
        return fila

    def proceso_de(self, caso_id: int) -> Proceso:
        return self.catalogo.proceso(self._fila_caso(caso_id)["tipo_proceso"])

    def datos(self, caso_id: int) -> dict[str, str]:
        return json.loads(self._fila_caso(caso_id)["datos_json"])

    def partes(self, caso_id: int) -> list[dict[str, Any]]:
        return [
            dict(f)
            for f in self._bd.execute(
                "SELECT * FROM partes WHERE caso_id = ? ORDER BY id", (caso_id,)
            )
        ]

    def obtener(self, caso_id: int) -> dict[str, Any]:
        """Todo lo del caso en un diccionario (para la pantalla y para los documentos)."""
        fila = self._fila_caso(caso_id)
        proceso = self.catalogo.proceso(fila["tipo_proceso"])
        cliente = self._bd.execute(
            "SELECT * FROM clientes WHERE id = ?", (fila["cliente_id"],)
        ).fetchone()
        self.ctx.auditar("ACCESO", "caso", caso_id)
        return {
            "caso": dict(fila) | {"datos": json.loads(fila["datos_json"])},
            "proceso": proceso,
            "cliente": dict(cliente),
            "partes": self.partes(caso_id),
            "hechos": [
                dict(h)
                for h in self._bd.execute(
                    "SELECT * FROM hechos WHERE caso_id = ? ORDER BY orden", (caso_id,)
                )
            ],
            "actuaciones": [
                dict(a)
                for a in self._bd.execute(
                    "SELECT * FROM actuaciones WHERE caso_id = ? ORDER BY fecha DESC, id DESC",
                    (caso_id,),
                )
            ],
            "terminos": self.terminos(caso_id),
            "documentos": [
                dict(d)
                for d in self._bd.execute(
                    "SELECT * FROM documentos WHERE caso_id = ? ORDER BY id DESC", (caso_id,)
                )
            ],
            "liquidaciones": [
                dict(x)
                for x in self._bd.execute(
                    "SELECT id, tipo, huella, creado_en FROM liquidaciones WHERE caso_id = ? "
                    "ORDER BY id DESC",
                    (caso_id,),
                )
            ],
            "completitud": self.completitud(caso_id),
            "anexos": [
                dict(a)
                for a in self._bd.execute(
                    "SELECT id, orden, fecha_documento, fecha_sugerida, categoria, titulo,"
                    " descripcion, nombre_original, ruta, huella, hecho_id FROM anexos"
                    " WHERE caso_id = ? ORDER BY orden, id",
                    (caso_id,),
                )
            ],
            "abonos": [
                dict(a)
                for a in self._bd.execute(
                    "SELECT * FROM abonos_caso WHERE caso_id = ? ORDER BY fecha, id", (caso_id,)
                )
            ],
        }

    def listar(self, texto: str = "", estado: str | None = "abierto") -> list[dict[str, Any]]:
        sql = (
            "SELECT c.*, cl.nombre AS cliente_nombre FROM casos c "
            "JOIN clientes cl ON cl.id = c.cliente_id WHERE c.despacho_id = ?"
        )
        args: list[Any] = [self.ctx.despacho_id]
        if estado:
            sql += " AND c.estado = ?"
            args.append(estado)
        if texto:
            sql += (
                " AND (c.titulo LIKE ? OR c.codigo LIKE ? OR c.radicado LIKE ?"
                " OR cl.nombre LIKE ?)"
            )
            args += [f"%{texto}%"] * 4
        return [dict(f) for f in self._bd.execute(sql + " ORDER BY c.actualizado_en DESC", args)]

    # ── Escritura ──────────────────────────────────────────────────────────────────────
    def abrir_caso(
        self,
        cliente_id: int,
        tipo_proceso: str,
        titulo: str,
        rol_cliente: str = "demandante",
        descripcion: str = "",
    ) -> int:
        proceso = self.catalogo.proceso(tipo_proceso)
        if not titulo.strip():
            raise DatoInvalido("El caso necesita un título corto.")
        if rol_cliente not in ("demandante", "demandado"):
            raise DatoInvalido("El cliente debe ser demandante o demandado.")
        with transaccion(self._bd):
            cliente = self._bd.execute(
                "SELECT * FROM clientes WHERE id = ? AND despacho_id = ?",
                (cliente_id, self.ctx.despacho_id),
            ).fetchone()
            if cliente is None:
                raise NoEncontrado(f"No existe el cliente {cliente_id}.")
            anio = self.ctx.reloj.hoy().year
            n = (
                self._bd.execute(
                    "SELECT COUNT(*) FROM casos WHERE codigo LIKE ?", (f"BAS-{anio}-%",)
                ).fetchone()[0]
                + 1
            )
            ahora = self.ctx.ahora_iso()
            cursor = self._bd.execute(
                "INSERT INTO casos (despacho_id, codigo, cliente_id, area, tipo_proceso,"
                " rol_cliente, titulo, descripcion, etapa, perfil_calendario, responsable_id,"
                " creado_en, actualizado_en) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    self.ctx.despacho_id,
                    f"BAS-{anio}-{n:04d}",
                    cliente_id,
                    proceso.area,
                    proceso.codigo,
                    rol_cliente,
                    titulo.strip(),
                    descripcion.strip(),
                    proceso.etapa_inicial,
                    proceso.perfil_calendario.value,
                    self.ctx.usuario_id,
                    ahora,
                    ahora,
                ),
            )
            caso_id = int(cursor.lastrowid)
            # El cliente queda como parte con su rol, para no pedir dos veces sus datos.
            self._bd.execute(
                "INSERT INTO partes (caso_id, rol, tipo_persona, nombre, documento_tipo,"
                " documento_numero, genero, direccion, correo, telefono)"
                " VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    caso_id,
                    rol_cliente,
                    cliente["tipo_persona"],
                    cliente["nombre"],
                    cliente["documento_tipo"],
                    cliente["documento_numero"],
                    cliente["genero"],
                    cliente["direccion"],
                    cliente["correo"],
                    cliente["telefono"],
                ),
            )
            self._conflicto_de_interes(caso_id)
            self.ctx.auditar(
                "CREAR", "caso", caso_id, {"tipo": tipo_proceso, "etapa": proceso.etapa_inicial}
            )
            self.ctx.publicar("caso.abierto", {"caso_id": caso_id})
        return caso_id

    def _conflicto_de_interes(self, caso_id: int) -> list[str]:
        """Advierte (sin bloquear) si una contraparte es o fue cliente del despacho."""
        avisos = []
        for parte in self._bd.execute(
            "SELECT nombre, documento_numero FROM partes WHERE caso_id = ? AND rol = 'demandado'",
            (caso_id,),
        ):
            if not parte["documento_numero"]:
                continue
            otro = self._bd.execute(
                "SELECT nombre FROM clientes WHERE documento_numero = ? AND despacho_id = ?",
                (parte["documento_numero"], self.ctx.despacho_id),
            ).fetchone()
            if otro:
                avisos.append(f"Posible conflicto de interés: {otro['nombre']} es cliente.")
        for aviso in avisos:
            self.ctx.publicar(
                "alerta",
                {
                    "caso_id": caso_id,
                    "nivel": "advertencia",
                    "titulo": "Conflicto de interés",
                    "cuerpo": aviso,
                },
            )
        return avisos

    def registrar_relato(
        self, caso_id: int, texto: str, extraccion: dict[str, Any] | None = None
    ) -> int:
        if not texto.strip():
            raise DatoInvalido("El relato está vacío.")
        self._fila_caso(caso_id)
        with transaccion(self._bd):
            cursor = self._bd.execute(
                "INSERT INTO relatos (caso_id, texto, extraccion_json, creado_en)"
                " VALUES (?,?,?,?)",
                (
                    caso_id,
                    texto,
                    json_canonico(extraccion) if extraccion else None,
                    self.ctx.ahora_iso(),
                ),
            )
            self.ctx.auditar("RELATO", "caso", caso_id, {"caracteres": len(texto)})
        return int(cursor.lastrowid)

    def aplicar_datos(self, caso_id: int, valores: dict[str, object]) -> dict[str, str]:
        """Valida cada valor con el catálogo y lo guarda. Devuelve los errores por campo."""
        proceso = self.proceso_de(caso_id)
        campos = {c.clave: c for c in (*self.catalogo.campos_comunes, *proceso.campos)}
        errores: dict[str, str] = {}
        limpios: dict[str, str] = {}
        for clave, valor in valores.items():
            if clave not in campos:
                errores[clave] = "Campo desconocido para este tipo de proceso."
                continue
            if valor is None or (isinstance(valor, str) and not valor.strip()):
                continue
            try:
                limpios[clave] = normalizar_valor(campos[clave], valor)
            except DatoInvalido as exc:
                errores[clave] = exc.mensaje
        if limpios:
            with transaccion(self._bd):
                datos = self.datos(caso_id) | limpios
                self._bd.execute(
                    "UPDATE casos SET datos_json = ?, actualizado_en = ? WHERE id = ?",
                    (json_canonico(datos), self.ctx.ahora_iso(), caso_id),
                )
                self.ctx.auditar("DATOS", "caso", caso_id, {"campos": sorted(limpios)})
                self.ctx.publicar("caso.datos", {"caso_id": caso_id, "campos": sorted(limpios)})
        return errores

    def agregar_parte(
        self,
        caso_id: int,
        rol: str,
        nombre: str,
        *,
        documento_tipo: str = "CC",
        documento_numero: str | None = None,
        genero: str = "X",
        tipo_persona: str = "natural",
        direccion: str | None = None,
        correo: str | None = None,
        telefono: str | None = None,
        fecha_nacimiento: str | None = None,
    ) -> int:
        proceso = self.proceso_de(caso_id)
        roles = {r.rol: r for r in proceso.partes}
        if rol not in roles:
            raise DatoInvalido(f"El rol «{rol}» no existe en «{proceso.nombre}».")
        if not nombre.strip():
            raise DatoInvalido("La parte necesita un nombre.")
        if genero not in GENEROS:
            raise DatoInvalido("Género: F, M o X (persona jurídica o sin dato).")
        if fecha_nacimiento:
            fecha_nacimiento = leer_fecha(fecha_nacimiento).isoformat()
        with transaccion(self._bd):
            if not roles[rol].multiple:
                existente = self._bd.execute(
                    "SELECT id FROM partes WHERE caso_id = ? AND rol = ?", (caso_id, rol)
                ).fetchone()
                if existente:
                    raise ReglaIncumplida(
                        f"Ya hay {roles[rol].etiqueta.lower()}; edite la parte existente."
                    )
            cursor = self._bd.execute(
                "INSERT INTO partes (caso_id, rol, tipo_persona, nombre, documento_tipo,"
                " documento_numero, genero, direccion, correo, telefono, fecha_nacimiento)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    caso_id,
                    rol,
                    tipo_persona,
                    nombre.strip(),
                    documento_tipo,
                    documento_numero,
                    genero,
                    direccion,
                    correo,
                    telefono,
                    fecha_nacimiento,
                ),
            )
            self._conflicto_de_interes(caso_id)
            self.ctx.auditar("PARTE", "caso", caso_id, {"rol": rol})
            self.ctx.publicar("caso.parte", {"caso_id": caso_id, "rol": rol})
        return int(cursor.lastrowid)

    def actualizar_parte(self, parte_id: int, **cambios: str | None) -> None:
        permitidos = {
            "nombre",
            "documento_tipo",
            "documento_numero",
            "genero",
            "direccion",
            "correo",
            "telefono",
            "fecha_nacimiento",
            "tipo_persona",
        }
        if not cambios or set(cambios) - permitidos:
            raise DatoInvalido("Cambios no permitidos en la parte.")
        if "genero" in cambios and cambios["genero"] not in GENEROS:
            raise DatoInvalido("Género: F, M o X.")
        if cambios.get("fecha_nacimiento"):
            cambios["fecha_nacimiento"] = leer_fecha(str(cambios["fecha_nacimiento"])).isoformat()
        with transaccion(self._bd):
            fila = self._bd.execute(
                "SELECT caso_id FROM partes WHERE id = ?", (parte_id,)
            ).fetchone()
            if fila is None:
                raise NoEncontrado("La parte no existe.")
            asignaciones = ", ".join(f"{k} = ?" for k in cambios)
            self._bd.execute(
                f"UPDATE partes SET {asignaciones} WHERE id = ?", (*cambios.values(), parte_id)
            )
            self.ctx.auditar("PARTE_EDITAR", "caso", fila["caso_id"], {"campos": sorted(cambios)})
            self.ctx.publicar("caso.parte", {"caso_id": fila["caso_id"]})

    def agregar_hecho(
        self,
        caso_id: int,
        texto: str,
        fecha_hecho: date | None = None,
        fuente: str = "relato",
        evidencia: str | None = None,
    ) -> int:
        if not texto.strip():
            raise DatoInvalido("El hecho está vacío.")
        self._fila_caso(caso_id)
        with transaccion(self._bd):
            orden = self._bd.execute(
                "SELECT COALESCE(MAX(orden), 0) + 1 FROM hechos WHERE caso_id = ?", (caso_id,)
            ).fetchone()[0]
            cursor = self._bd.execute(
                "INSERT INTO hechos (caso_id, orden, texto, fecha_hecho, fuente, evidencia,"
                " creado_en) VALUES (?,?,?,?,?,?,?)",
                (
                    caso_id,
                    orden,
                    texto.strip(),
                    fecha_hecho.isoformat() if fecha_hecho else None,
                    fuente,
                    evidencia,
                    self.ctx.ahora_iso(),
                ),
            )
        return int(cursor.lastrowid)

    def completitud(self, caso_id: int) -> EstadoCompletitud:
        proceso = self.proceso_de(caso_id)
        partes = [
            ParteResumen(
                p["rol"], p["nombre"], p["documento_numero"], p["fecha_nacimiento"], p["direccion"]
            )
            for p in self.partes(caso_id)
        ]
        return faltantes(proceso, self.datos(caso_id), partes, self.catalogo.campos_comunes)

    def cambiar_etapa(self, caso_id: int, etapa: str) -> None:
        proceso = self.proceso_de(caso_id)
        proceso.etapa(etapa)
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE casos SET etapa = ?, actualizado_en = ? WHERE id = ?",
                (etapa, self.ctx.ahora_iso(), caso_id),
            )
            self.ctx.auditar("ETAPA", "caso", caso_id, {"etapa": etapa})
            self.ctx.publicar("caso.etapa", {"caso_id": caso_id, "etapa": etapa})

    def cambiar_estado(self, caso_id: int, nuevo: str) -> None:
        actual = EstadoCaso(self._fila_caso(caso_id)["estado"])
        destino = EstadoCaso(nuevo)
        if not puede_cambiar(actual, destino):
            raise ReglaIncumplida(f"Un caso «{actual}» no puede pasar a «{destino}».")
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE casos SET estado = ?, actualizado_en = ? WHERE id = ?",
                (destino.value, self.ctx.ahora_iso(), caso_id),
            )
            self.ctx.auditar("ESTADO", "caso", caso_id, {"de": actual, "a": destino})

    def vincular_radicado(
        self,
        caso_id: int,
        radicado: str,
        despacho_judicial: str = "",
        enlace_expediente: str = "",
        carpeta_expediente: str = "",
    ) -> str:
        """Guarda el radicado de 23 dígitos (validación estructural) y activa la vigilancia."""
        try:
            r = parsear_radicado(radicado)
        except RadicadoInvalido as exc:
            raise DatoInvalido(str(exc)) from exc
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE casos SET radicado = ?, despacho_judicial = COALESCE(NULLIF(?, ''), "
                "despacho_judicial), enlace_expediente = COALESCE(NULLIF(?, ''), "
                "enlace_expediente), carpeta_expediente = COALESCE(NULLIF(?, ''), "
                "carpeta_expediente), actualizado_en = ? WHERE id = ?",
                (
                    r.compacto,
                    despacho_judicial,
                    enlace_expediente,
                    carpeta_expediente,
                    self.ctx.ahora_iso(),
                    caso_id,
                ),
            )
            self._bd.execute(
                "INSERT OR IGNORE INTO vigilancias (caso_id, fuente, parametro) VALUES (?,?,?)",
                (caso_id, "rama_judicial", r.compacto),
            )
            if carpeta_expediente:
                self._bd.execute(
                    "INSERT OR IGNORE INTO vigilancias (caso_id, fuente, parametro)"
                    " VALUES (?,?,?)",
                    (caso_id, "carpeta", carpeta_expediente),
                )
            self.ctx.auditar("RADICADO", "caso", caso_id, {"radicado": r.compacto})
        return r.formateado

    def vincular_enlace(self, caso_id: int, enlace: str, despacho_judicial: str = "") -> None:
        """Expediente sin radicado conocido (o con micrositio propio): vigila el enlace web.

        Solo se aceptan enlaces https; el vigilante descarga con GET condicional y propone
        actuaciones cuando la página o sus documentos cambian."""
        enlace = enlace.strip()
        if not re.fullmatch(r"https://[^\s<>\"']{8,2000}", enlace):
            raise DatoInvalido("El enlace del expediente debe empezar por https:// y ser válido.")
        self._fila_caso(caso_id)
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE casos SET enlace_expediente = ?, despacho_judicial = COALESCE("
                "NULLIF(?, ''), despacho_judicial), actualizado_en = ? WHERE id = ?",
                (enlace, despacho_judicial, self.ctx.ahora_iso(), caso_id),
            )
            self._bd.execute(
                "INSERT OR IGNORE INTO vigilancias (caso_id, fuente, parametro) VALUES (?,?,?)",
                (caso_id, "enlace_web", enlace),
            )
            self.ctx.auditar("ENLACE", "caso", caso_id, {"enlace": enlace[:120]})

    # ── Abonos (pagos del deudor) ────────────────────────────────────────────────────────
    def registrar_abono(
        self,
        caso_id: int,
        fecha: str | date,
        monto: object,
        referencia: str = "Abono",
        anexo_id: int | None = None,
    ) -> int:
        """Pago parcial del deudor. Entra a toda liquidación posterior del caso."""
        self._fila_caso(caso_id)
        dia = fecha if isinstance(fecha, date) else leer_fecha(fecha)
        if dia > self.ctx.reloj.hoy():
            raise DatoInvalido("Un abono no puede tener fecha futura.")
        valor = a_decimal(monto)
        if valor <= 0:
            raise DatoInvalido("El abono debe ser mayor que cero.")
        with transaccion(self._bd):
            if anexo_id is not None:
                anexo = self._bd.execute(
                    "SELECT caso_id FROM anexos WHERE id = ?", (anexo_id,)
                ).fetchone()
                if anexo is None or anexo["caso_id"] != caso_id:
                    raise DatoInvalido("El soporte no pertenece a este caso.")
            cursor = self._bd.execute(
                "INSERT INTO abonos_caso (caso_id, fecha, monto, referencia, anexo_id, creado_en)"
                " VALUES (?,?,?,?,?,?)",
                (
                    caso_id,
                    dia.isoformat(),
                    format(valor, "f"),
                    (referencia or "Abono").strip()[:120],
                    anexo_id,
                    self.ctx.ahora_iso(),
                ),
            )
            self.ctx.auditar("ABONO", "caso", caso_id, {"fecha": dia, "monto": format(valor, "f")})
            self.ctx.publicar("caso.abono", {"caso_id": caso_id})
        return int(cursor.lastrowid)

    def eliminar_abono(self, abono_id: int) -> None:
        fila = self._bd.execute(
            "SELECT caso_id, fecha, monto FROM abonos_caso WHERE id = ?", (abono_id,)
        ).fetchone()
        if fila is None:
            raise NoEncontrado("El abono no existe.")
        self._fila_caso(fila["caso_id"])
        with transaccion(self._bd):
            self._bd.execute("DELETE FROM abonos_caso WHERE id = ?", (abono_id,))
            self.ctx.auditar(
                "ABONO_ELIMINAR",
                "caso",
                fila["caso_id"],
                {"fecha": fila["fecha"], "monto": fila["monto"]},
            )
            self.ctx.publicar("caso.abono", {"caso_id": fila["caso_id"]})

    def abonos(self, caso_id: int) -> list[Abono]:
        return [
            Abono(date.fromisoformat(f["fecha"]), a_decimal(f["monto"]), f["referencia"])
            for f in self._bd.execute(
                "SELECT fecha, monto, referencia FROM abonos_caso WHERE caso_id = ?"
                " ORDER BY fecha, id",
                (caso_id,),
            )
        ]

    # ── Actuaciones y términos ───────────────────────────────────────────────────────────
    def registrar_actuacion(
        self,
        caso_id: int,
        fecha: date,
        tipo: str,
        descripcion: str,
        anotacion: str = "",
        origen: str = "manual",
        id_externo: str | None = None,
        clasificacion: dict[str, Any] | None = None,
    ) -> tuple[int, bool]:
        """Registra una actuación. Idempotente por huella. Devuelve (id, es_nueva).

        Las que vienen del portal o de la carpeta entran como «propuesta» (puerta G3: un
        humano confirma antes de que nazcan términos definitivos).
        """
        self._fila_caso(caso_id)
        huella = huella_contenido(
            {
                "fecha": fecha,
                "descripcion": descripcion.strip(),
                "anotacion": anotacion.strip(),
                "id": id_externo,
            }
        )
        estado = "confirmada" if origen == "manual" else "propuesta"
        with transaccion(self._bd):
            existente = self._bd.execute(
                "SELECT id FROM actuaciones WHERE caso_id = ? AND huella = ?", (caso_id, huella)
            ).fetchone()
            if existente:
                return int(existente["id"]), False
            cursor = self._bd.execute(
                "INSERT INTO actuaciones (caso_id, fecha, tipo, descripcion, anotacion, origen,"
                " id_externo, huella, estado, clasificacion_json, creado_en)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    caso_id,
                    fecha.isoformat(),
                    tipo,
                    descripcion.strip(),
                    anotacion.strip(),
                    origen,
                    id_externo,
                    huella,
                    estado,
                    json_canonico(clasificacion) if clasificacion else None,
                    self.ctx.ahora_iso(),
                ),
            )
            actuacion_id = int(cursor.lastrowid)
            self._bd.execute(
                "UPDATE casos SET actualizado_en = ? WHERE id = ?", (self.ctx.ahora_iso(), caso_id)
            )
            self.ctx.auditar("ACTUACION", "caso", caso_id, {"tipo": tipo, "origen": origen})
            self.ctx.publicar(
                "actuacion.nueva", {"caso_id": caso_id, "actuacion_id": actuacion_id}
            )
        return actuacion_id, True

    def etapa_sugerida(self, caso_id: int) -> str | None:
        """Etapa a la que apuntan las actuaciones CONFIRMADAS (nunca cambia sola: sugiere).

        Regla: se busca, de la más reciente a la más antigua, la primera actuación cuyo tipo
        coincide con una etapa del proceso posterior a la actual."""
        proceso = self.proceso_de(caso_id)
        claves = [e.clave for e in proceso.etapas]
        actual = self._fila_caso(caso_id)["etapa"]
        posicion = claves.index(actual) if actual in claves else 0
        equivalencias: dict[str, tuple[str, ...]] = {
            "admision": ("radicada",),
            "inadmision": ("radicada",),
            "radicacion": ("radicada",),
            "mandamiento_pago": ("mandamiento",),
            "notificacion": ("notificacion",),
            "audiencia": ("audiencia",),
            "sentencia": ("sentencia", "fallo"),
            "fallo": ("fallo", "sentencia"),
            "liquidacion_credito": ("liquidacion",),
            "auto_liquidacion": ("liquidacion",),
            "archivo": ("terminado",),
            "terminacion": ("terminado",),
        }
        for fila in self._bd.execute(
            "SELECT tipo FROM actuaciones WHERE caso_id = ? AND estado = 'confirmada'"
            " ORDER BY fecha DESC, id DESC",
            (caso_id,),
        ):
            tipo = str(fila["tipo"]).lower()
            for destino in equivalencias.get(tipo, (tipo,)):
                if destino in claves and claves.index(destino) > posicion:
                    return destino
        return None

    def terminos_sugeridos(
        self, caso_id: int, tipo_actuacion: str, fecha_notificacion: date
    ) -> list[tuple[str, int, str, str, Vencimiento]]:
        """(descripción, días, unidad, norma, vencimiento) para una actuación notificada."""
        fila = self._fila_caso(caso_id)
        proceso = self.catalogo.proceso(fila["tipo_proceso"])
        perfil = PerfilCalendario(fila["perfil_calendario"])
        salida = []
        for t in self.catalogo.terminos_para(tipo_actuacion, proceso.clase, fila["rol_cliente"]):
            salida.append(
                (
                    t.descripcion,
                    t.cantidad,
                    t.unidad,
                    t.norma,
                    self._vencer(fecha_notificacion, t.cantidad, t.unidad, perfil),
                )
            )
        return salida

    def _vencer(
        self, inicio: date, cantidad: int, unidad: str, perfil: PerfilCalendario
    ) -> Vencimiento:
        if unidad == "dias":
            return self.calendario.sumar_dias(inicio, cantidad, perfil)
        if unidad == "meses":
            return self.calendario.sumar_meses(inicio, cantidad, perfil)
        if unidad == "anios":
            return self.calendario.sumar_anios(inicio, cantidad, perfil)
        raise DatoInvalido(f"Unidad de plazo desconocida: {unidad}")

    def crear_termino(
        self,
        caso_id: int,
        descripcion: str,
        fecha_inicio: date,
        cantidad: int,
        unidad: str,
        norma: str = "",
        actuacion_id: int | None = None,
        provisional: bool = False,
    ) -> int:
        fila = self._fila_caso(caso_id)
        perfil = PerfilCalendario(fila["perfil_calendario"])
        v = self._vencer(fecha_inicio, cantidad, unidad, perfil)
        with transaccion(self._bd):
            cursor = self._bd.execute(
                "INSERT INTO terminos (caso_id, actuacion_id, descripcion, fecha_inicio, cantidad,"
                " unidad, perfil, vencimiento, norma, provisional, traza_json, alertas_json,"
                " creado_en) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    caso_id,
                    actuacion_id,
                    descripcion,
                    fecha_inicio.isoformat(),
                    cantidad,
                    unidad,
                    perfil.value,
                    v.fecha.isoformat(),
                    norma,
                    int(provisional),
                    json_canonico([(d, m) for d, m in v.traza]),
                    json_canonico(list(v.alertas)),
                    self.ctx.ahora_iso(),
                ),
            )
            self.ctx.auditar(
                "TERMINO", "caso", caso_id, {"descripcion": descripcion, "vence": v.fecha}
            )
        return int(cursor.lastrowid)

    def confirmar_actuacion(self, actuacion_id: int, fecha_notificacion: date) -> list[int]:
        """Puerta G3: el abogado confirma la actuación y la fecha de notificación; solo
        entonces nacen los términos definitivos (los provisionales se anulan)."""
        fila = self._bd.execute(
            "SELECT * FROM actuaciones WHERE id = ?", (actuacion_id,)
        ).fetchone()
        if fila is None:
            raise NoEncontrado("La actuación no existe.")
        if fecha_notificacion < date.fromisoformat(fila["fecha"]):
            raise DatoInvalido("La notificación no puede ser anterior a la actuación.")
        creados = []
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE actuaciones SET estado = 'confirmada', fecha_notificacion = ?,"
                " confirmada_por = ? WHERE id = ?",
                (fecha_notificacion.isoformat(), self.ctx.usuario_id, actuacion_id),
            )
            self._bd.execute(
                "UPDATE terminos SET estado = 'anulado' WHERE actuacion_id = ?"
                " AND provisional = 1",
                (actuacion_id,),
            )
            for desc, cant, unidad, norma, _ in self.terminos_sugeridos(
                fila["caso_id"], fila["tipo"], fecha_notificacion
            ):
                creados.append(
                    self.crear_termino(
                        fila["caso_id"],
                        desc,
                        fecha_notificacion,
                        cant,
                        unidad,
                        norma,
                        actuacion_id,
                    )
                )
            self.ctx.auditar(
                "CONFIRMAR_ACTUACION",
                "caso",
                fila["caso_id"],
                {"actuacion_id": actuacion_id, "notificacion": fecha_notificacion},
            )
        return creados

    def descartar_actuacion(self, actuacion_id: int) -> None:
        with transaccion(self._bd):
            self._bd.execute(
                "UPDATE actuaciones SET estado = 'descartada' WHERE id = ?", (actuacion_id,)
            )
            self._bd.execute(
                "UPDATE terminos SET estado = 'anulado' WHERE actuacion_id = ?", (actuacion_id,)
            )

    def cumplir_termino(self, termino_id: int) -> None:
        with transaccion(self._bd):
            self._bd.execute("UPDATE terminos SET estado = 'cumplido' WHERE id = ?", (termino_id,))
            self.ctx.auditar("TERMINO_CUMPLIDO", "termino", termino_id)

    def terminos(
        self, caso_id: int | None = None, solo_abiertos: bool = False
    ) -> list[dict[str, Any]]:
        sql = (
            "SELECT t.*, c.codigo, c.titulo FROM terminos t JOIN casos c ON c.id = t.caso_id "
            "WHERE c.despacho_id = ?"
        )
        args: list[Any] = [self.ctx.despacho_id]
        if caso_id is not None:
            sql += " AND t.caso_id = ?"
            args.append(caso_id)
        if solo_abiertos:
            sql += " AND t.estado = 'abierto'"
        hoy = self.ctx.reloj.hoy()
        salida = []
        for fila in self._bd.execute(sql + " ORDER BY t.vencimiento", args):
            vence = date.fromisoformat(fila["vencimiento"])
            perfil = PerfilCalendario(fila["perfil"])
            restantes = self.calendario.dias_habiles_entre(hoy, vence, perfil)
            if vence < hoy:
                restantes = -1
            salida.append(
                dict(fila)
                | {
                    "dias_habiles_restantes": restantes,
                    "semaforo": semaforo(restantes)
                    if fila["estado"] == "abierto"
                    else fila["estado"],
                    "alertas": json.loads(fila["alertas_json"]),
                }
            )
        return salida

    def calcular_plazos_sustantivos(self, caso_id: int) -> list[int]:
        """Prescripción y caducidad desde los datos del caso (idempotente)."""
        proceso = self.proceso_de(caso_id)
        datos = self.datos(caso_id)
        creados = []
        with transaccion(self._bd):
            for plazo in proceso.plazos_sustantivos:
                if not datos.get(plazo.desde_campo):
                    continue
                self._bd.execute(
                    "UPDATE terminos SET estado = 'anulado' WHERE caso_id = ? AND descripcion = ?"
                    " AND actuacion_id IS NULL AND estado = 'abierto'",
                    (caso_id, plazo.descripcion),
                )
                creados.append(
                    self.crear_termino(
                        caso_id,
                        plazo.descripcion,
                        date.fromisoformat(datos[plazo.desde_campo]),
                        plazo.cantidad,
                        plazo.unidad,
                        plazo.norma,
                    )
                )
        return creados

    # ── Cálculo ──────────────────────────────────────────────────────────────────────────
    def liquidar(
        self,
        caso_id: int,
        fecha_corte: date,
        abonos: list[Abono] | None = None,
        parametros: ProveedorParametros | None = None,
        fin_vigencia: date | None = None,
    ) -> int:
        """Liquida según el módulo de cálculo del proceso y guarda el resultado con huella."""
        proceso = self.proceso_de(caso_id)
        self.motor.exigir_modulo_disponible(proceso.modulo_calculo)
        estado = self.completitud(caso_id)
        datos = self.datos(caso_id)
        abonos = self.abonos(caso_id) if abonos is None else abonos
        if proceso.modulo_calculo == "alimentos":
            requeridos = ("cuota_mensual", "fecha_titulo", "dia_pago", "cuotas_adeudadas_desde")
            if faltan := [c for c in requeridos if not datos.get(c)]:
                raise ReglaIncumplida(f"Faltan datos para liquidar: {', '.join(faltan)}.")
            partidas, alertas = self.motor.cuotas_alimentos(
                a_decimal(datos["cuota_mensual"]),
                date.fromisoformat(datos["fecha_titulo"]),
                date.fromisoformat(datos["cuotas_adeudadas_desde"]),
                int(datos["dia_pago"]),
                fecha_corte,
                datos.get("tipo_reajuste", "Ninguno"),
                parametros,
                fin_vigencia,
            )
        elif proceso.modulo_calculo == "mora_civil":
            if not datos.get("capital") or not datos.get("fecha_exigibilidad"):
                raise ReglaIncumplida("Faltan el capital y la fecha de exigibilidad.")
            partidas = [
                Partida(
                    date.fromisoformat(datos["fecha_exigibilidad"]),
                    a_decimal(datos["capital"]),
                    "Capital",
                )
            ]
            alertas = []
        else:
            raise ReglaIncumplida("Este tipo de proceso no tiene liquidación de dinero.")
        resultado = self.motor.liquidar_interes_legal(partidas, abonos, fecha_corte)
        if not estado.completo:
            alertas.append("El caso aún tiene datos pendientes; revise antes de usar la cifra.")
        cuerpo = asdict(resultado) | {"alertas": [*resultado.alertas, *alertas]}
        entrada = {"partidas": partidas, "abonos": abonos, "corte": fecha_corte}
        with transaccion(self._bd):
            cursor = self._bd.execute(
                "INSERT INTO liquidaciones (caso_id, tipo, entrada_json, resultado_json, huella,"
                " motor_version, creado_en, huella_entrada) VALUES (?,?,?,?,?,?,?,?)",
                (
                    caso_id,
                    proceso.modulo_calculo,
                    json_canonico(entrada),
                    json_canonico(cuerpo),
                    resultado.huella,
                    resultado.version_motor,
                    self.ctx.ahora_iso(),
                    self.huella_entrada(caso_id, fecha_corte, abonos),
                ),
            )
            self.ctx.auditar(
                "LIQUIDAR",
                "caso",
                caso_id,
                {"huella": resultado.huella, "saldo": resultado.saldo_total},
            )
        return int(cursor.lastrowid)

    def huella_entrada(
        self, caso_id: int, fecha_corte: date, abonos: list[Abono] | None = None
    ) -> str:
        """Huella de todo lo que determina una liquidación (datos, abonos, corte, módulo).

        Dos liquidaciones con la misma huella de entrada dan el mismo resultado: el cálculo
        automático no repite trabajo ni llena la bitácora de duplicados."""
        proceso = self.proceso_de(caso_id)
        return huella_contenido(
            {
                "modulo": proceso.modulo_calculo,
                "datos": self.datos(caso_id),
                "abonos": self.abonos(caso_id) if abonos is None else abonos,
                "corte": fecha_corte,
            }
        )

    def liquidacion_por_entrada(self, caso_id: int, huella_entrada: str) -> int | None:
        fila = self._bd.execute(
            "SELECT id FROM liquidaciones WHERE caso_id = ? AND huella_entrada = ?"
            " ORDER BY id DESC LIMIT 1",
            (caso_id, huella_entrada),
        ).fetchone()
        return int(fila["id"]) if fila else None

    def liquidacion(self, liquidacion_id: int) -> dict[str, Any]:
        fila = self._bd.execute(
            "SELECT * FROM liquidaciones WHERE id = ?", (liquidacion_id,)
        ).fetchone()
        if fila is None:
            raise NoEncontrado("La liquidación no existe.")
        return dict(fila) | {"resultado": json.loads(fila["resultado_json"])}

    def ultima_liquidacion(self, caso_id: int) -> dict[str, Any] | None:
        fila = self._bd.execute(
            "SELECT id FROM liquidaciones WHERE caso_id = ? ORDER BY id DESC LIMIT 1", (caso_id,)
        ).fetchone()
        return self.liquidacion(fila["id"]) if fila else None

    def paquete_para_conocimiento(self, caso_id: int) -> dict[str, Any]:
        """Lo que el gestor de conocimiento debe saber ANTES de analizar: hechos, fechas,
        obligaciones exactas y plazos. Sin datos de contacto (minimización, Ley 1581)."""
        todo = self.obtener(caso_id)
        proceso: Proceso = todo["proceso"]
        liq = self.ultima_liquidacion(caso_id)
        return {
            "proceso": {
                "codigo": proceso.codigo,
                "nombre": proceso.nombre,
                "area": proceso.area,
                "via": proceso.via,
                "normas_base": list(proceso.normas_base),
            },
            "etapa": todo["caso"]["etapa"],
            "rol_cliente": todo["caso"]["rol_cliente"],
            "datos": todo["caso"]["datos"],
            "partes": [{"rol": p["rol"], "nombre": p["nombre"]} for p in todo["partes"]],
            "hechos": [h["texto"] for h in todo["hechos"]],
            "terminos_abiertos": [
                {"descripcion": t["descripcion"], "vence": t["vencimiento"], "norma": t["norma"]}
                for t in todo["terminos"]
                if t["estado"] == "abierto"
            ],
            "ultima_actuacion": todo["actuaciones"][0] if todo["actuaciones"] else None,
            "liquidacion": None
            if liq is None
            else {
                "saldo_total": liq["resultado"]["saldo_total"],
                "huella": liq["huella"],
                "corte": liq["resultado"]["fecha_corte"],
            },
            "faltantes": [p.etiqueta for p in todo["completitud"].preguntas],
        }
