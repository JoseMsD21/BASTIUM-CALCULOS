"""Rutas de la suite conectada: formatos del despacho, anexos, abonos, diagnóstico,
preguntas jurídicas, borrador blindado, blindaje, versión final, calidad y usuarios.

Mismo patrón que `app.py`: sin reglas de negocio aquí, todo pasa por los servicios.
"""

from __future__ import annotations

import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from starlette.routing import Route

from app.gestor.casos.anexos import CATEGORIAS
from app.gestor.documentos import checklists
from app.gestor.documentos.diccionario import generar_guia
from app.gestor.documentos.registro import TIPOS, inspeccionar
from app.gestor.nucleo.errores import BastiumError, DatoInvalido, NoEncontrado
from app.gestor.plataforma.usuarios import ROLES
from app.gestor.sistema import Sistema

Pagina = Callable[..., HTMLResponse]
Ir = Callable[..., RedirectResponse]
Formulario = Callable[[Request], Awaitable[dict[str, str]]]
MAXIMO_SUBIDA = 50 * 1024 * 1024


async def _guardar_subida(archivo: Any, carpeta: Path) -> tuple[Path, str]:
    """Escribe el archivo subido en una carpeta temporal; devuelve (ruta, nombre original)."""
    if not isinstance(archivo, UploadFile) or not archivo.filename:
        raise DatoInvalido("Elija un archivo.")
    contenido = await archivo.read()
    if len(contenido) > MAXIMO_SUBIDA:
        raise DatoInvalido("El archivo supera 50 MB.")
    nombre = Path(archivo.filename).name
    ruta = carpeta / f"subida{Path(nombre).suffix.lower()}"
    ruta.write_bytes(contenido)
    return ruta, nombre


def rutas_suite(sistema: Sistema, pagina: Pagina, ir: Ir, formulario: Formulario) -> list[Route]:
    def mensaje(exc: Exception) -> str:
        return getattr(exc, "mensaje", None) or f"Dato faltante: {exc}"

    # ── Formatos del despacho ────────────────────────────────────────────────────────────
    async def plantillas(request: Request) -> HTMLResponse | RedirectResponse:
        if sistema.documentos is None:
            return ir("/", error="El automatizador de documentos no está en esta licencia.")
        registro = sistema.documentos.registro
        return pagina(
            request,
            "plantillas.html",
            plantillas=registro.listar(),
            tipos=TIPOS,
            areas=sistema.catalogo.areas,
            procesos=sistema.catalogo.procesos,
            reglas=sorted(checklists.REGLAS),
            carpeta=registro.carpeta,
        )

    async def plantilla_detalle(request: Request) -> HTMLResponse:
        if sistema.documentos is None:
            raise NoEncontrado("El automatizador de documentos no está en esta licencia.")
        p = sistema.documentos.registro.obtener(request.path_params["clave"])
        informe = inspeccionar(p.ruta, sistema.catalogo)
        return pagina(request, "plantilla.html", p=p, informe=informe)

    async def plantillas_accion(request: Request) -> RedirectResponse:
        if sistema.documentos is None:
            return ir("/", error="El automatizador de documentos no está en esta licencia.")
        registro = sistema.documentos.registro
        accion = request.path_params["accion"]
        async with request.form() as datos:
            try:
                if accion == "subir":
                    with tempfile.TemporaryDirectory() as tmp:
                        ruta, _ = await _guardar_subida(datos.get("archivo"), Path(tmp))
                        procesos = [str(v) for v in datos.getlist("procesos") if v] or None
                        etapas = [
                            e.strip() for e in str(datos.get("etapas", "")).split(",") if e.strip()
                        ] or None
                        reglas = [str(v) for v in datos.getlist("checklist") if v] or None
                        p, informe = registro.registrar(
                            ruta,
                            str(datos.get("clave", "")),
                            str(datos.get("titulo", "")),
                            tipo=str(datos.get("tipo", "escrito")),
                            area=str(datos.get("area", "*")) or "*",
                            procesos=procesos,
                            etapas=etapas,
                            checklist=reglas,
                            requiere_liquidacion=(datos.get("requiere_liquidacion") == "si")
                            or None,
                        )
                    estado = (
                        "listo para aprobar" if informe.valida else "con variables por corregir"
                    )
                    return ir(f"/plantillas/{p.clave}", ok=f"Formato v{p.version} {estado}.")
                if accion == "escanear":
                    hechos = registro.escanear_carpeta()
                    return ir("/plantillas", ok=f"Formatos leídos de la carpeta: {len(hechos)}.")
                clave = str(datos.get("clave", ""))
                if accion == "aprobar":
                    registro.aprobar(clave)
                    return ir(f"/plantillas/{clave}", ok="Formato aprobado por el despacho.")
                if accion == "desactivar":
                    registro.desactivar(clave)
                    return ir("/plantillas", ok="Formato desactivado.")
            except (BastiumError, KeyError, ValueError) as exc:
                return ir("/plantillas", error=mensaje(exc))
            return ir("/plantillas", error="Acción desconocida.")

    async def plantillas_guia(request: Request) -> FileResponse:
        destino = sistema.config.carpeta / "GUIA_VARIABLES_FORMATOS.docx"
        generar_guia(sistema.catalogo, destino)
        return FileResponse(
            destino,
            filename=destino.name,
            media_type=("application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        )

    # ── Caso: acciones de la suite ───────────────────────────────────────────────────────
    async def caso_suite(request: Request) -> RedirectResponse:
        caso_id = int(request.path_params["caso_id"])
        accion = request.path_params["accion"]
        destino = f"/casos/{caso_id}"
        try:
            if accion in {"anexo", "importar"}:
                return await _caso_archivo(request, caso_id, accion, destino)
            f = await formulario(request)
            return await _caso_formulario(caso_id, accion, f, destino)
        except (BastiumError, KeyError, ValueError) as exc:
            return ir(destino, error=mensaje(exc))

    async def _caso_archivo(
        request: Request, caso_id: int, accion: str, destino: str
    ) -> RedirectResponse:
        async with request.form() as datos:
            if accion == "anexo":
                with tempfile.TemporaryDirectory() as tmp:
                    ruta, nombre = await _guardar_subida(datos.get("archivo"), Path(tmp))
                    r = sistema.anexos.subir(
                        caso_id,
                        ruta,
                        nombre,
                        categoria=str(datos.get("categoria") or "") or None,
                        titulo=str(datos.get("titulo", "")),
                        fecha_documento=str(datos.get("fecha") or "") or None,
                    )
                if r.get("repetido"):
                    return ir(destino + "#anexos", ok="Ese archivo ya estaba en el expediente.")
                extra = (
                    f" Parece un pago de {r['abono_sugerido']}: regístrelo como abono si lo es."
                    if r.get("abono_sugerido")
                    else ""
                )
                return ir(destino + "#anexos", ok=f"Anexo {r['orden']} guardado.{extra}")
            if sistema.vigilancia is None:
                return ir(destino, error="La vigilancia judicial no está en esta licencia.")
            texto = str(datos.get("texto", "")).strip()
            archivo = datos.get("archivo")
            if isinstance(archivo, UploadFile) and archivo.filename:
                texto = (await archivo.read()).decode("utf-8-sig", "replace")
            resumen = sistema.vigilancia.importar(caso_id, texto)
            return ir(
                destino + "#actuaciones",
                ok=f"Importadas {resumen['nuevas']} actuaciones nuevas "
                f"({resumen['repetidas']} ya estaban). Confírmelas para fijar términos.",
            )

    async def _caso_formulario(
        caso_id: int, accion: str, f: dict[str, str], destino: str
    ) -> RedirectResponse:
        if accion == "anexo_editar":
            sistema.anexos.actualizar(
                int(f["anexo_id"]),
                fecha_documento=f.get("fecha") or None,
                categoria=f.get("categoria") or None,
            )
            return ir(destino + "#anexos", ok="Anexo actualizado y reordenado por fecha.")
        if accion == "abono":
            sistema.casos.registrar_abono(
                caso_id,
                f["fecha"],
                f["monto"],
                f.get("referencia") or "Abono",
                int(f["anexo_id"]) if f.get("anexo_id") else None,
            )
            return ir(
                destino + "#liquidacion", ok="Abono registrado: la liquidación se actualiza sola."
            )
        if accion == "abono_eliminar":
            sistema.casos.eliminar_abono(int(f["abono_id"]))
            return ir(destino + "#liquidacion", ok="Abono eliminado.")
        if accion == "responsable":
            sistema.usuarios.asignar_responsable(caso_id, int(f["usuario_id"]))
            return ir(destino, ok="Responsable asignado: recibirá avisos y borradores.")
        if accion == "enlace":
            sistema.casos.vincular_enlace(
                caso_id, f.get("enlace", ""), f.get("despacho_judicial", "")
            )
            return ir(destino, ok="Enlace del expediente en vigilancia.")
        if accion == "preguntas":
            tipo = f.get("tipo", "demanda")
            sistema.preguntas.preparar(caso_id, tipo)
            resumen = await run_in_threadpool(sistema.preguntas.resolver, caso_id)
            return ir(
                destino + "#preguntas",
                ok=f"Respondidas con fuentes: {resumen['respondidas']}; abiertas: "
                f"{resumen['abiertas']}.",
            )
        if accion == "preguntas_exportar":
            ruta = sistema.preguntas.exportar(caso_id, sistema.config.carpeta / "cuadernos")
            return ir(destino + "#preguntas", ok=f"Consulta para NotebookLM lista en {ruta}.")
        if accion == "preguntas_importar":
            r = sistema.preguntas.importar(caso_id, f.get("respuesta", ""))
            return ir(
                destino + "#preguntas",
                ok=f"Registradas {r['registradas']}; citas sin respaldo: {r['sin_respaldo']}.",
            )
        if accion == "pregunta_responder":
            sistema.preguntas.responder_manual(int(f["pregunta_id"]), f.get("respuesta", ""))
            return ir(destino + "#preguntas", ok="Respuesta guardada y verificada.")
        if accion == "pregunta_marcar":
            sistema.preguntas.marcar(int(f["pregunta_id"]), f["estado"])
            return ir(destino + "#preguntas", ok="Pregunta actualizada.")
        if accion == "borrador":
            if sistema.orquestador is None:
                return ir(
                    destino, error="El automatizador de documentos no está en esta licencia."
                )
            r = await run_in_threadpool(
                sistema.orquestador.producir_y_enviar_borrador,
                caso_id,
                f["plantilla"],
                extras={"solicitud": f.get("solicitud", "")},
                forzar=f.get("forzar") == "si",
            )
            if r.estado == "faltan_datos":
                return ir(
                    destino,
                    error="Faltan datos antes de redactar: "
                    + "; ".join(p["pregunta"] for p in r.preguntas[:4]),
                )
            documento = r.documento or {}
            return ir(f"/documentos/{documento.get('id')}/blindaje", ok=" · ".join(r.pasos[-3:]))
        raise DatoInvalido("Acción desconocida.")

    async def caso_linea(request: Request) -> HTMLResponse:
        caso_id = int(request.path_params["caso_id"])
        return pagina(
            request,
            "linea.html",
            c=sistema.casos.obtener(caso_id),
            eventos=sistema.anexos.linea_de_tiempo(caso_id),
        )

    async def anexo_descargar(request: Request) -> FileResponse:
        anexo = sistema.anexos.obtener(int(request.path_params["anexo_id"]))
        ruta = Path(anexo["ruta"])
        if not ruta.exists():
            raise NoEncontrado("El archivo ya no está en la carpeta del caso.")
        return FileResponse(ruta, filename=anexo["nombre_original"])

    # ── Documento: blindaje y versión final ──────────────────────────────────────────────
    async def documento_blindaje(request: Request) -> HTMLResponse:
        documento_id = int(request.path_params["documento_id"])
        if sistema.documentos is None:
            raise NoEncontrado("El automatizador de documentos no está en esta licencia.")
        info = sistema.documentos.informe(documento_id)
        envios = [
            e
            for e in sistema.envio.historial(info["caso_id"])
            if e["documento_id"] == documento_id
        ]
        return pagina(
            request,
            "blindaje.html",
            d=info,
            revision=sistema.adversarial.ultima(documento_id),
            envios=envios,
        )

    async def documento_final(request: Request) -> RedirectResponse:
        documento_id = int(request.path_params["documento_id"])
        destino = f"/documentos/{documento_id}/blindaje"
        async with request.form() as datos:
            try:
                if sistema.documentos is None:
                    raise NoEncontrado("El automatizador de documentos no está en esta licencia.")
                with tempfile.TemporaryDirectory() as tmp:
                    ruta, _ = await _guardar_subida(datos.get("archivo"), Path(tmp))
                    cambios = sistema.documentos.registrar_version_final(documento_id, ruta)
            except BastiumError as exc:
                return ir(destino, error=exc.mensaje)
            return ir(
                destino,
                ok=f"Versión final registrada: {cambios['cambios']} cambios "
                "medidos para mejorar el formato.",
            )

    # ── Calidad ──────────────────────────────────────────────────────────────────────────
    async def calidad(request: Request) -> HTMLResponse | RedirectResponse:
        if sistema.calidad is None:
            return ir("/", error="El control de calidad no está en esta licencia.")
        dias = int(request.query_params.get("dias", "30") or 30)
        periodo = sistema.calidad.periodo(max(1, min(dias, 3650)))
        return pagina(
            request,
            "calidad.html",
            i=sistema.calidad.indicadores(periodo),
            eventos=sistema.calidad.eventos(),
            dias=dias,
        )

    async def calidad_gestionar(request: Request) -> RedirectResponse:
        f = await formulario(request)
        try:
            if sistema.calidad is None:
                raise NoEncontrado("El control de calidad no está en esta licencia.")
            sistema.calidad.gestionar(
                int(f["evento_id"]),
                causa_raiz=f.get("causa_raiz", ""),
                accion_mejora=f.get("accion_mejora", ""),
                cerrar=f.get("cerrar") == "si",
            )
        except (BastiumError, KeyError, ValueError) as exc:
            return ir("/calidad", error=mensaje(exc))
        return ir("/calidad", ok="Causa raíz y acción de mejora registradas.")

    async def calidad_descarga(request: Request) -> Response:
        if sistema.calidad is None:
            raise NoEncontrado("El control de calidad no está en esta licencia.")
        formato = request.path_params["formato"]
        if formato == "informe.md":
            return Response(
                sistema.calidad.informe_markdown(),
                media_type="text/markdown",
                headers={"Content-Disposition": 'attachment; filename="informe-calidad.md"'},
            )
        if formato == "eventos.csv":
            return Response(
                sistema.calidad.eventos_csv(),
                media_type="text/csv",
                headers={"Content-Disposition": 'attachment; filename="eventos-calidad.csv"'},
            )
        raise NoEncontrado("Formato desconocido.")

    # ── Usuarios ─────────────────────────────────────────────────────────────────────────
    async def usuarios_accion(request: Request) -> RedirectResponse:
        f = await formulario(request)
        try:
            if request.path_params["accion"] == "crear":
                sistema.usuarios.crear(
                    f.get("nombre", ""), f.get("rol", "abogado"), f.get("correo") or None
                )
                return ir("/ajustes#usuarios", ok="Usuario creado.")
            if request.path_params["accion"] == "editar":
                sistema.usuarios.actualizar(
                    int(f["usuario_id"]),
                    correo=f.get("correo", ""),
                    rol=f.get("rol") or None,
                    activo=f.get("activo", "si") == "si",
                )
                return ir("/ajustes#usuarios", ok="Usuario actualizado.")
        except (BastiumError, KeyError, ValueError) as exc:
            return ir("/ajustes#usuarios", error=mensaje(exc))
        return ir("/ajustes", error="Acción desconocida.")

    return [
        Route("/plantillas", plantillas),
        Route("/plantillas/guia", plantillas_guia),
        Route("/plantillas/accion/{accion:str}", plantillas_accion, methods=["POST"]),
        Route("/plantillas/{clave:str}", plantilla_detalle),
        Route("/casos/{caso_id:int}/linea", caso_linea),
        Route("/casos/{caso_id:int}/suite/{accion:str}", caso_suite, methods=["POST"]),
        Route("/anexos/{anexo_id:int}", anexo_descargar),
        Route("/documentos/{documento_id:int}/blindaje", documento_blindaje),
        Route("/documentos/{documento_id:int}/final", documento_final, methods=["POST"]),
        Route("/calidad", calidad),
        Route("/calidad/gestionar", calidad_gestionar, methods=["POST"]),
        Route("/calidad/{formato:str}", calidad_descarga),
        Route("/usuarios/{accion:str}", usuarios_accion, methods=["POST"]),
    ]


CONTEXTO_CASO = {"categorias": CATEGORIAS, "roles": ROLES}
