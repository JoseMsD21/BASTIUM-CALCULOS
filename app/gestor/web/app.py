"""Rutas de la interfaz. Sin reglas de negocio: todo pasa por los servicios del `Sistema`.

Patrón de cada pantalla: leer → mostrar; formulario → servicio → redirigir con mensaje
(«flash») en la URL. Los errores de dominio se muestran en español junto al formulario.
"""

from __future__ import annotations

import asyncio
import json
import logging
import tempfile
import urllib.parse
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    Response,
)
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from app.core.letras import monto_en_letras
from app.gestor import __version__
from app.gestor.casos.dominio import leer_fecha
from app.gestor.conocimiento import cuadernos
from app.gestor.extraccion.extractor import Extractor
from app.gestor.motor import Abono, ParametrosEscritorio, ParametrosManuales
from app.gestor.nucleo.dinero import formatear_moneda, leer_monto
from app.gestor.nucleo.errores import BastiumError, DatoInvalido, NoEncontrado
from app.gestor.nucleo.fechas import fecha_larga
from app.gestor.plataforma.licencias import MODULOS
from app.gestor.sistema import Sistema
from app.gestor.web.acceso import (
    COOKIE_USUARIO,
    INGRESAR,
    AccesoUsuarios,
    Sesiones,
)
from app.gestor.web.rutas_suite import CONTEXTO_CASO, rutas_suite
from app.gestor.web.seguridad import Llave, SeguridadLocal

CARPETA = Path(__file__).resolve().parent
# Ancizar Sans (Universidad Nacional de Colombia) ya viaja con el motor de escritorio: se sirve
# desde aquí, sin CDN ni descargas.
FUENTES = CARPETA.parents[1] / "assets" / "fonts"
registro = logging.getLogger("app.gestor.web")


def _entorno() -> Environment:
    entorno = Environment(
        loader=FileSystemLoader(CARPETA / "plantillas"), autoescape=select_autoescape(["html"])
    )
    entorno.filters["moneda"] = lambda v: (
        formatear_moneda(Decimal(str(v))) if v not in (None, "") else ""
    )
    entorno.filters["fecha"] = lambda v: fecha_larga(date.fromisoformat(str(v)[:10])) if v else ""
    entorno.filters["letras"] = lambda v: monto_en_letras(Decimal(str(v)), "escrito") if v else ""
    return entorno


def leer_abonos(texto: str) -> list[Abono]:
    """Una línea por abono: «15/01/2026; 100.000»."""
    abonos = []
    for numero, linea in enumerate(texto.splitlines(), 1):
        if not linea.strip():
            continue
        partes = [p.strip() for p in linea.replace("\t", ";").split(";")]
        if len(partes) < 2:
            raise DatoInvalido(f"Abono de la línea {numero}: use «fecha; valor».")
        abonos.append(
            Abono(
                leer_fecha(partes[0]),
                leer_monto(partes[1]),
                partes[2] if len(partes) > 2 else "Abono",
            )
        )
    return abonos


class UnaPeticionALaVez:
    """Serializa las peticiones: la interfaz comparte una conexión SQLite y es de un solo
    usuario local; así ninguna transacción se mezcla con otra (ni con el trabajo en hilos).

    Después de cada POST entrega los eventos pendientes (`al_escribir`): el cálculo
    automático y los avisos quedan listos antes de que el navegador pinte la siguiente
    pantalla, sin esperar al vigilante en segundo plano."""

    def __init__(self, app: Any, al_escribir: Callable[[], object] | None = None) -> None:
        self.app = app
        self.cerrojo = asyncio.Lock()
        self.al_escribir = al_escribir

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http" or scope["path"].startswith(("/estaticos/", "/salud")):
            await self.app(scope, receive, send)
            return
        async with self.cerrojo:
            if scope.get("method") == "POST" and self.al_escribir is not None:
                await self.app(scope, receive, self._tras_respuesta(send))
            else:
                await self.app(scope, receive, send)

    def _tras_respuesta(self, send: Any) -> Any:
        async def enviar(mensaje: Any) -> None:
            if mensaje["type"] == "http.response.start" and self.al_escribir is not None:
                try:
                    await run_in_threadpool(self.al_escribir)
                except Exception:  # un evento roto nunca impide responder
                    registro.exception("Error al entregar eventos tras la escritura")
            await send(mensaje)

        return enviar


def crear_app(sistema: Sistema, llave: Llave | None = None) -> Starlette:
    llave = llave or Llave()
    entorno = _entorno()
    sesiones = Sesiones(sistema.ctx.reloj)

    def base(request: Request) -> dict[str, Any]:
        return {
            "request": request,
            "usuario_actual": getattr(request.state, "usuario", None),
            "csrf": llave.ficha_csrf(),
            "version": __version__,
            "mensaje": request.query_params.get("ok"),
            "error": request.query_params.get("error"),
            "modulos": sistema.config.modulos,
            "despacho": sistema.config.seccion("despacho"),
            "avisos_sin_leer": len(sistema.notificador.pendientes()),
            "hoy": sistema.ctx.reloj.hoy(),
        }

    def pagina(request: Request, plantilla: str, estado: int = 200, **datos: Any) -> HTMLResponse:
        html = entorno.get_template(plantilla).render(**base(request), **datos)
        return HTMLResponse(html, status_code=estado)

    def ir(ruta: str, ok: str | None = None, error: str | None = None) -> RedirectResponse:
        parametros = {k: v for k, v in {"ok": ok, "error": error}.items() if v}
        sufijo = ("?" + urllib.parse.urlencode(parametros)) if parametros else ""
        return RedirectResponse(ruta + sufijo, status_code=303)

    async def formulario(request: Request) -> dict[str, str]:
        async with request.form() as datos:
            return {k: str(v) for k, v in datos.items() if k != "csrf"}

    # ── Ingreso, salida y contraseña propia ─────────────────────────────────────────────
    async def ingresar(request: Request) -> Response:
        if request.method == "GET":
            return pagina(request, "ingresar.html", usuarios=sistema.usuarios.pueden_ingresar())
        f = await formulario(request)
        try:
            usuario = await run_in_threadpool(
                sistema.usuarios.autenticar, int(f.get("usuario_id") or 0), f.get("clave", "")
            )
        except BastiumError as exc:
            return ir(INGRESAR, error=exc.mensaje)
        destino = "/mi-clave" if usuario["clave_temporal"] else "/"
        respuesta = ir(destino, ok=f"Bienvenido, {usuario['nombre']}.")
        respuesta.set_cookie(
            COOKIE_USUARIO, sesiones.abrir(usuario["id"]), httponly=True, samesite="strict"
        )
        return respuesta

    async def salir(request: Request) -> RedirectResponse:
        usuario = getattr(request.state, "usuario", None)
        sesiones.cerrar(request.cookies.get(COOKIE_USUARIO))
        if usuario is not None:
            sistema.usuarios.registrar_salida(usuario["id"])
        respuesta = ir(INGRESAR, ok="Sesión cerrada.")
        respuesta.delete_cookie(COOKIE_USUARIO)
        return respuesta

    async def mi_clave(request: Request) -> Response:
        usuario = getattr(request.state, "usuario", None)
        if request.method == "GET":
            return pagina(request, "mi_clave.html")
        f = await formulario(request)
        activando = usuario is None
        try:
            if f.get("nueva", "") != f.get("confirmacion", ""):
                raise DatoInvalido("La confirmación no coincide con la contraseña nueva.")
            await run_in_threadpool(
                sistema.usuarios.establecer_clave,
                sistema.ctx.usuario_id,
                f.get("nueva", ""),
                f.get("actual") or None,
            )
        except BastiumError as exc:
            volver = "/ajustes#acceso" if activando else "/mi-clave"
            return ir(volver, error=exc.mensaje)
        if activando:
            return ir(INGRESAR, ok="Acceso con contraseña activado. Entre con su contraseña.")
        return ir("/", ok="Contraseña cambiada.")

    async def clave_temporal(request: Request) -> Response:
        f = await formulario(request)
        try:
            usuario_id = int(f.get("usuario_id") or 0)
            clave = await run_in_threadpool(sistema.usuarios.asignar_temporal, usuario_id)
        except BastiumError as exc:
            return ir("/ajustes#usuarios", error=exc.mensaje)
        sesiones.cerrar_usuario(usuario_id)
        respuesta = pagina(
            request,
            "clave_temporal.html",
            clave=clave,
            usuario=sistema.usuarios.obtener(usuario_id),
        )
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    # ── Inicio ──────────────────────────────────────────────────────────────────────────
    async def inicio(request: Request) -> HTMLResponse:
        terminos = [t for t in sistema.casos.terminos(solo_abiertos=True)][:25]
        seguimiento = sistema.clientes.seguimiento() if sistema.modulo("clientes") else []
        return pagina(
            request,
            "inicio.html",
            terminos=terminos,
            avisos=sistema.notificador.pendientes(8),
            seguimiento=[s for s in seguimiento if s.nivel != "verde"][:10],
            casos=sistema.casos.listar()[:8],
        )

    async def salud(request: Request) -> JSONResponse:
        return JSONResponse({"estado": "ok", "version": __version__})

    # ── Casos ───────────────────────────────────────────────────────────────────────────
    async def casos_lista(request: Request) -> HTMLResponse:
        texto = request.query_params.get("q", "")
        estado = request.query_params.get("estado", "abierto") or None
        return pagina(request, "casos.html", casos=sistema.casos.listar(texto, estado), q=texto)

    async def caso_nuevo(request: Request) -> HTMLResponse | RedirectResponse:
        if request.method == "GET":
            return pagina(
                request,
                "caso_nuevo.html",
                catalogo=sistema.catalogo,
                clientes=sistema.clientes.listar(),
                cliente_id=request.query_params.get("cliente"),
            )
        f = await formulario(request)
        try:
            if f.get("cliente_id"):
                cliente_id = int(f["cliente_id"])
            else:
                cliente_id = sistema.clientes.crear(
                    f.get("nombre", ""),
                    f.get("documento") or None,
                    documento_tipo=f.get("documento_tipo", "CC"),
                    genero=f.get("genero", "X"),
                    tipo_persona=f.get("tipo_persona", "natural"),
                    telefono=f.get("telefono") or None,
                    correo=f.get("correo") or None,
                    ciudad=f.get("ciudad") or None,
                    autoriza_datos=f.get("autoriza") == "si",
                )
            caso_id = sistema.casos.abrir_caso(
                cliente_id, f["tipo_proceso"], f.get("titulo", ""), f.get("rol", "demandante")
            )
        except (BastiumError, KeyError, ValueError) as exc:
            return ir("/casos/nuevo", error=getattr(exc, "mensaje", str(exc)))
        relato = f.get("relato", "").strip()
        if relato:
            return await _extraer_y_proponer(caso_id, relato)
        return ir(f"/casos/{caso_id}", ok="Caso creado. Complete los datos que faltan.")

    async def _extraer_y_proponer(caso_id: int, relato: str) -> RedirectResponse:
        proceso = sistema.casos.proceso_de(caso_id)
        nombres = tuple(p["nombre"] for p in sistema.casos.partes(caso_id))
        extractor = Extractor(sistema.enrutador)
        propuesta = await run_in_threadpool(
            extractor.proponer, relato, proceso, sistema.catalogo.campos_comunes, caso_id, nombres
        )
        sistema.casos.registrar_relato(caso_id, relato, propuesta.como_dict())
        return ir(f"/casos/{caso_id}/propuesta")

    async def caso_propuesta(request: Request) -> HTMLResponse | RedirectResponse:
        caso_id = int(request.path_params["caso_id"])
        fila = sistema.ctx.conexion.execute(
            "SELECT * FROM relatos WHERE caso_id = ? ORDER BY id DESC LIMIT 1", (caso_id,)
        ).fetchone()
        if fila is None:
            return ir(f"/casos/{caso_id}")
        propuesta = json.loads(fila["extraccion_json"] or "{}")
        if request.method == "GET":
            return pagina(
                request,
                "propuesta.html",
                caso=sistema.casos.obtener(caso_id),
                propuesta=propuesta,
                relato=fila["texto"],
            )
        f = await formulario(request)
        valores = {
            d["clave"]: d["valor"]
            for i, d in enumerate(propuesta.get("campos", []))
            if f.get(f"campo_{i}") == "si"
        }
        errores = sistema.casos.aplicar_datos(caso_id, valores)
        for i, p in enumerate(propuesta.get("partes", [])):
            if f.get(f"parte_{i}") == "si":
                try:
                    sistema.casos.agregar_parte(
                        caso_id,
                        p["rol"],
                        p["nombre"],
                        documento_numero=p.get("documento"),
                        genero=p.get("genero", "X"),
                    )
                except BastiumError as exc:
                    errores[p["nombre"]] = exc.mensaje
        for i, h in enumerate(propuesta.get("hechos", [])):
            if f.get(f"hecho_{i}") == "si":
                sistema.casos.agregar_hecho(
                    caso_id,
                    h["texto"],
                    date.fromisoformat(h["fecha"]) if h.get("fecha") else None,
                    "relato",
                    h.get("evidencia"),
                )
        if propuesta.get("radicado") and f.get("radicado") == "si":
            sistema.casos.vincular_radicado(caso_id, propuesta["radicado"])
        if errores:
            detalle = "; ".join(f"{k}: {v}" for k, v in errores.items())
            return ir(f"/casos/{caso_id}", error=detalle)
        return ir(f"/casos/{caso_id}", ok="Datos aplicados. Revise lo que falta.")

    async def caso_detalle(request: Request) -> HTMLResponse:
        caso_id = int(request.path_params["caso_id"])
        caso = sistema.casos.obtener(caso_id)
        sugeridos = sistema.documentos.sugeridos(caso_id) if sistema.documentos else []
        mensaje = sistema.clientes.mensaje_estado(caso_id) if sistema.modulo("clientes") else ""
        return pagina(
            request,
            "caso.html",
            c=caso,
            sugeridos=sugeridos,
            plantillas=(sistema.documentos.registro.listar() if sistema.documentos else []),
            liquidacion=sistema.casos.ultima_liquidacion(caso_id),
            mensaje_estado=mensaje,
            campos=(*sistema.catalogo.campos_comunes, *caso["proceso"].campos),
            diagnostico=sistema.diagnostico.diagnosticar(caso_id),
            preguntas=sistema.preguntas.listar(caso_id),
            usuarios=sistema.usuarios.listar(solo_activos=True),
            tipos_escrito=("demanda", "tutela", "peticion", "memorial", "liquidacion"),
            **CONTEXTO_CASO,
        )

    async def caso_accion(request: Request) -> RedirectResponse:
        caso_id = int(request.path_params["caso_id"])
        accion = request.path_params["accion"]
        f = await formulario(request)
        destino = f"/casos/{caso_id}"
        try:
            if accion == "datos":
                errores = sistema.casos.aplicar_datos(caso_id, f)
                if errores:
                    return ir(destino, error="; ".join(f"{k}: {v}" for k, v in errores.items()))
                return ir(
                    destino,
                    ok="Datos guardados. Plazos y liquidación se recalculan "
                    "solos con los datos completos.",
                )
            if accion == "relato":
                return await _extraer_y_proponer(caso_id, f.get("relato", ""))
            if accion == "parte":
                sistema.casos.agregar_parte(
                    caso_id,
                    f["rol"],
                    f.get("nombre", ""),
                    documento_tipo=f.get("documento_tipo", "CC"),
                    documento_numero=f.get("documento") or None,
                    genero=f.get("genero", "X"),
                    tipo_persona=f.get("tipo_persona", "natural"),
                    direccion=f.get("direccion") or None,
                    correo=f.get("correo") or None,
                    telefono=f.get("telefono") or None,
                    fecha_nacimiento=f.get("fecha_nacimiento") or None,
                )
                return ir(destino, ok="Parte agregada.")
            if accion == "hecho":
                fecha = leer_fecha(f["fecha"]) if f.get("fecha") else None
                sistema.casos.agregar_hecho(caso_id, f.get("texto", ""), fecha, "abogado")
                return ir(destino, ok="Hecho agregado.")
            if accion == "etapa":
                sistema.casos.cambiar_etapa(caso_id, f["etapa"])
                return ir(destino, ok="Etapa actualizada.")
            if accion == "radicado":
                formateado = sistema.casos.vincular_radicado(
                    caso_id,
                    f.get("radicado", ""),
                    f.get("despacho_judicial", ""),
                    f.get("enlace_expediente", ""),
                    f.get("carpeta_expediente", ""),
                )
                return ir(destino, ok=f"Radicado {formateado} vinculado y en vigilancia.")
            if accion == "actuacion":
                sistema.casos.registrar_actuacion(
                    caso_id,
                    leer_fecha(f["fecha"]),
                    f["tipo"],
                    f.get("descripcion", ""),
                    f.get("anotacion", ""),
                )
                return ir(destino, ok="Actuación registrada.")
            if accion == "confirmar":
                creados = sistema.casos.confirmar_actuacion(
                    int(f["actuacion_id"]), leer_fecha(f["fecha_notificacion"])
                )
                return ir(destino, ok=f"Actuación confirmada. Términos creados: {len(creados)}.")
            if accion == "descartar":
                sistema.casos.descartar_actuacion(int(f["actuacion_id"]))
                return ir(destino, ok="Actuación descartada.")
            if accion == "termino_cumplido":
                sistema.casos.cumplir_termino(int(f["termino_id"]))
                return ir(destino, ok="Término marcado como cumplido.")
            if accion == "liquidar":
                corte = leer_fecha(f["corte"]) if f.get("corte") else sistema.ctx.reloj.hoy()
                parametros = _parametros(f)
                sistema.casos.liquidar(
                    caso_id, corte, leer_abonos(f.get("abonos", "")), parametros
                )
                return ir(destino + "#liquidacion", ok="Liquidación calculada y sellada.")
            if accion == "documento" and sistema.documentos:
                resultado = await run_in_threadpool(
                    sistema.documentos.generar,
                    caso_id,
                    f["plantilla"],
                    {"solicitud": f.get("solicitud", "")},
                )
                estado = resultado["estado"].replace("_", " ")
                return ir(destino + "#documentos", ok=f"Documento generado ({estado}).")
            if accion == "estado":
                sistema.casos.cambiar_estado(caso_id, f["estado"])
                return ir(destino, ok="Estado del caso actualizado.")
        except (BastiumError, KeyError, ValueError) as exc:
            return ir(destino, error=getattr(exc, "mensaje", None) or f"Dato faltante: {exc}")
        return ir(destino, error="Acción desconocida.")

    def _parametros(f: dict[str, str]) -> Any:
        if f.get("fuente_parametros") == "escritorio":
            return ParametrosEscritorio()
        smmlv = {}
        for linea in f.get("smmlv", "").splitlines():
            if ";" in linea:
                anio, valor = linea.split(";", 1)
                smmlv[int(anio.strip())] = leer_monto(valor)
        fuente = f.get("fuente_texto") or "Digitado por el despacho"
        return ParametrosManuales(smmlv, fuente=fuente)

    async def documento_descargar(request: Request) -> FileResponse:
        info = sistema.documentos.informe(int(request.path_params["documento_id"]))
        ruta = Path(info["ruta"])
        if not ruta.exists():
            raise NoEncontrado("El archivo ya no está en la carpeta del caso.")
        return FileResponse(
            ruta,
            filename=ruta.name,
            media_type=("application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        )

    async def documento_informe(request: Request) -> HTMLResponse:
        info = sistema.documentos.informe(int(request.path_params["documento_id"]))
        return pagina(request, "informe.html", d=info)

    # ── Clientes ────────────────────────────────────────────────────────────────────────
    async def clientes_lista(request: Request) -> HTMLResponse:
        return pagina(
            request,
            "clientes.html",
            clientes=sistema.clientes.listar(request.query_params.get("q", "")),
            seguimiento={s.cliente_id: s for s in sistema.clientes.seguimiento()},
        )

    async def cliente_detalle(request: Request) -> HTMLResponse | RedirectResponse:
        cliente_id = int(request.path_params["cliente_id"])
        if request.method == "POST":
            f = await formulario(request)
            try:
                compromisos = []
                if f.get("compromiso"):
                    vence = (
                        leer_fecha(f["compromiso_vence"]) if f.get("compromiso_vence") else None
                    )
                    compromisos.append(
                        (f["compromiso"], f.get("compromiso_responsable", "despacho"), vence)
                    )
                sistema.clientes.registrar_contacto(
                    cliente_id,
                    f.get("canal", "telefono"),
                    f.get("resumen", ""),
                    sentido=f.get("sentido", "saliente"),
                    lo_informado=f.get("lo_informado", ""),
                    caso_id=int(f["caso_id"]) if f.get("caso_id") else None,
                    compromisos=compromisos,
                    calificacion=int(f["calificacion"]) if f.get("calificacion") else None,
                    horas_respuesta=(
                        int(f["horas_respuesta"]) if f.get("horas_respuesta") else None
                    ),
                    falla=f.get("falla", ""),
                )
            except (BastiumError, ValueError) as exc:
                return ir(f"/clientes/{cliente_id}", error=getattr(exc, "mensaje", str(exc)))
            return ir(f"/clientes/{cliente_id}", ok="Contacto registrado.")
        return pagina(
            request,
            "cliente.html",
            cl=sistema.clientes.obtener(cliente_id),
            traza=sistema.clientes.trazabilidad(cliente_id)[:60],
        )

    async def compromiso_cumplido(request: Request) -> RedirectResponse:
        f = await formulario(request)
        sistema.clientes.cumplir_compromiso(int(f["compromiso_id"]))
        return ir(f"/clientes/{f['cliente_id']}", ok="Compromiso cumplido.")

    # ── Conocimiento ────────────────────────────────────────────────────────────────────
    async def conocimiento(request: Request) -> HTMLResponse | RedirectResponse:
        if sistema.corpus is None:
            return ir("/", error="El gestor de conocimiento no está en esta licencia.")
        respuesta = None
        q = request.query_params.get("q", "")
        coleccion = request.query_params.get("coleccion") or None
        if q:
            respuesta = await run_in_threadpool(sistema.conocimiento.responder, q, coleccion)
        return pagina(
            request,
            "conocimiento.html",
            colecciones=sistema.corpus.colecciones(),
            documentos=sistema.corpus.documentos(),
            respuesta=respuesta,
            q=q,
            coleccion=coleccion,
            areas=sistema.catalogo.areas,
            notas=cuadernos.notas(sistema.corpus)[:10],
        )

    async def conocimiento_accion(request: Request) -> RedirectResponse:
        accion = request.path_params["accion"]
        async with request.form() as datos:
            try:
                if accion == "ingerir":
                    archivo = datos["archivo"]
                    sufijo = Path(archivo.filename or "documento.txt").suffix
                    with tempfile.TemporaryDirectory() as tmp:
                        ruta = Path(tmp) / f"fuente{sufijo}"
                        ruta.write_bytes(await archivo.read())
                        sistema.corpus.ingerir(
                            ruta,
                            str(datos["coleccion"]),
                            str(datos["titulo"]),
                            str(datos["tipo"]),
                            str(datos["referencia"]),
                            str(datos.get("fuente_url", "")),
                            datos.get("verificado") == "si",
                        )
                    return ir("/conocimiento", ok="Fuente cargada e indexada.")
                if accion == "exportar":
                    destino = sistema.config.carpeta / "cuadernos"
                    carpeta = cuadernos.exportar_coleccion(
                        sistema.corpus, str(datos["coleccion"]), destino
                    )
                    return ir("/conocimiento", ok=f"Paquete para NotebookLM listo en {carpeta}.")
                if accion == "respuesta":
                    r = cuadernos.registrar_respuesta(
                        sistema.corpus,
                        str(datos["coleccion"]),
                        str(datos["pregunta"]),
                        str(datos["respuesta"]),
                    )
                    sin = len(r["sin_respaldo"])
                    return ir(
                        "/conocimiento", ok=f"Respuesta guardada. Citas sin respaldo: {sin}."
                    )
            except (BastiumError, KeyError) as exc:
                return ir("/conocimiento", error=getattr(exc, "mensaje", None) or f"Falta: {exc}")
            return ir("/conocimiento", error="Acción desconocida.")

    # ── Avisos, vigilancia, ajustes ─────────────────────────────────────────────────────
    async def avisos(request: Request) -> HTMLResponse:
        return pagina(request, "avisos.html", avisos=sistema.notificador.pendientes(200))

    async def aviso_leido(request: Request) -> RedirectResponse:
        f = await formulario(request)
        sistema.notificador.marcar_leida(int(f["aviso_id"]))
        return ir(f.get("volver", "/avisos"))

    async def vigilar_ahora(request: Request) -> RedirectResponse:
        if sistema.vigilancia is None:
            return ir("/", error="La vigilancia judicial no está en esta licencia.")
        resumen = await run_in_threadpool(sistema.vigilancia.revisar_todo)
        return ir(
            "/",
            ok=f"Expedientes revisados: {resumen['revisadas']}; novedades: "
            f"{resumen['novedades']}; con error: {resumen['errores']}.",
        )

    async def ajustes(request: Request) -> HTMLResponse:
        enrutador = sistema.enrutador
        return pagina(
            request,
            "ajustes.html",
            carpeta=sistema.config.carpeta,
            todos_modulos=MODULOS,
            errores=sistema.errores_licencia,
            proveedores=sorted(enrutador.proveedores) if enrutador else [],
            consumo=enrutador.consumo_hoy() if enrutador else 0,
            presupuesto=enrutador.presupuesto_diario if enrutador else 0,
            usuarios=sistema.usuarios.listar(),
            acceso_activo=sistema.usuarios.acceso_activo(),
            roles=CONTEXTO_CASO["roles"],
            envio=sistema.config.valor("envio", "modo", "bandeja_eml"),
            respaldos=sistema.respaldos.estado(),
        )

    async def respaldos_accion(request: Request) -> Response:
        accion = request.path_params["accion"]
        if accion == "configurar":
            clave = sistema.respaldos.configurar()
            hecho = await run_in_threadpool(sistema.respaldos.respaldar_ahora)
            respuesta = pagina(request, "clave_recuperacion.html", clave=clave, hecho=hecho)
            respuesta.headers["Cache-Control"] = "no-store"
            return respuesta
        if accion == "ahora":
            hecho = await run_in_threadpool(sistema.respaldos.respaldar_ahora)
            aviso = f" {hecho['error_segunda_copia']}" if hecho["error_segunda_copia"] else ""
            return ir("/ajustes#respaldos", ok=f"Respaldo cifrado: {hecho['archivo']}.{aviso}")
        if accion == "probar":
            prueba = await run_in_threadpool(sistema.respaldos.probar_restauracion)
            if prueba["resultado"] == "correcta":
                return ir(
                    "/ajustes#respaldos",
                    ok=f"Prueba de restauración correcta: {prueba['detalle']}",
                )
            return ir(
                "/ajustes#respaldos", error=f"Prueba de restauración fallida: {prueba['detalle']}"
            )
        raise NoEncontrado("Acción de respaldos desconocida.")

    async def letras_api(request: Request) -> JSONResponse:
        """Cifra en letras para el campo que se está digitando (sin red: es local)."""
        try:
            valor = leer_monto(request.query_params.get("valor", ""))
            return JSONResponse(
                {
                    "letras": monto_en_letras(abs(valor), "escrito"),
                    "cifra": formatear_moneda(valor),
                }
            )
        except (BastiumError, ValueError):
            return JSONResponse({"letras": "", "cifra": ""})

    async def error_dominio(request: Request, exc: Exception) -> HTMLResponse:
        mensaje = getattr(exc, "mensaje", "Ocurrió un error inesperado.")
        return pagina(request, "error.html", getattr(exc, "estado_http", 500), detalle=mensaje)

    rutas = [
        Route("/", inicio),
        Route("/salud", salud),
        Route(INGRESAR, ingresar, methods=["GET", "POST"]),
        Route("/salir", salir, methods=["POST"]),
        Route("/mi-clave", mi_clave, methods=["GET", "POST"]),
        Route("/usuarios/clave-temporal", clave_temporal, methods=["POST"]),
        Route("/casos", casos_lista),
        Route("/casos/nuevo", caso_nuevo, methods=["GET", "POST"]),
        Route("/casos/{caso_id:int}", caso_detalle),
        Route("/casos/{caso_id:int}/propuesta", caso_propuesta, methods=["GET", "POST"]),
        Route("/casos/{caso_id:int}/{accion:str}", caso_accion, methods=["POST"]),
        Route("/documentos/{documento_id:int}", documento_descargar),
        Route("/documentos/{documento_id:int}/informe", documento_informe),
        Route("/clientes", clientes_lista),
        Route("/clientes/{cliente_id:int}", cliente_detalle, methods=["GET", "POST"]),
        Route("/compromisos/cumplido", compromiso_cumplido, methods=["POST"]),
        Route("/conocimiento", conocimiento),
        Route("/conocimiento/{accion:str}", conocimiento_accion, methods=["POST"]),
        Route("/avisos", avisos),
        Route("/avisos/leido", aviso_leido, methods=["POST"]),
        Route("/vigilar", vigilar_ahora, methods=["POST"]),
        Route("/ajustes", ajustes),
        Route("/respaldos/{accion:str}", respaldos_accion, methods=["POST"]),
        Route("/api/letras", letras_api),
        *rutas_suite(sistema, pagina, ir, formulario),
        *(
            [Mount("/estaticos/fuentes", StaticFiles(directory=FUENTES), name="fuentes")]
            if FUENTES.is_dir()
            else []
        ),
        Mount("/estaticos", StaticFiles(directory=CARPETA / "estaticos"), name="estaticos"),
    ]
    app = Starlette(routes=rutas, exception_handlers={BastiumError: error_dominio})
    # Orden (de afuera hacia adentro): llave de arranque → una petición a la vez → usuario.
    app.add_middleware(AccesoUsuarios, sistema=sistema, sesiones=sesiones)
    app.add_middleware(UnaPeticionALaVez, al_escribir=sistema.ctx.despachar)
    app.add_middleware(SeguridadLocal, llave=llave)
    app.state.llave = llave
    app.state.sesiones = sesiones
    return app
