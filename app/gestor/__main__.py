"""Lanzador del gestor de casos: `python -m app.gestor [orden]`.

Hasta terminar el Sprint 131, bloque P (cifrado en reposo y permisos por rol; los respaldos
cifrados y las contraseñas ya están),
el gestor solo corre en modo demostración: `demo` crea una carpeta con datos ficticios y la
marca; cualquier otra orden exige `--datos` apuntando a una carpeta así marcada.

Órdenes:
  demo                          crea la carpeta de demostración (datos ficticios) y la abre
  (ninguna) | iniciar           abre el gestor en el navegador y vigila en segundo plano
  app <aplicativo>              abre solo un aplicativo con lo mínimo que necesita:
                                casos | clientes | documentos | verificador | vigilancia |
                                conocimiento | calidad | calculos
  vigilar                       revisa todos los expedientes una vez (tareas programadas)
  respaldos-configurar          crea la llave de los respaldos y muestra la clave de
                                recuperación (una sola vez: imprímala y guárdela)
  respaldar                     respaldo cifrado ahora (también corre solo cada día)
  probar-restauracion [archivo] restaura el último respaldo en una carpeta temporal y deja
                                constancia (prueba trimestral)
  restaurar <archivo> <carpeta> restaura un respaldo en una carpeta NUEVA; sin llave en este
                                equipo, pide la clave de recuperación
  clave-temporal [usuario]      entrega una contraseña temporal (por defecto al administrador
                                principal): sirve si olvidó la suya. Exige acceso al equipo
  plantillas                    reconstruye las plantillas base que falten
  formatos [archivo|carpeta]    registra formatos .docx del despacho (por defecto los de
                                <datos>/plantillas/despacho) e informa sus variables
  guia-formatos [archivo.docx]  escribe la guía de variables para quien diseña formatos
  diagnostico <caso>            etapa, faltantes, documentos y siguiente paso del caso
  borrador <caso> <formato>     produce, verifica, blinda y entrega el borrador al abogado
  importar-actuaciones <caso> <archivo>   JSON/CSV/texto de la Consulta de Procesos
  calidad [dias]                informe de calidad (Markdown) de los últimos N días
  estado                        resumen: carpeta, módulos, IA y conteos
<caso> es el código (BAS-2026-0001) o el número interno.
"""

from __future__ import annotations

import argparse
import logging
import shutil
import sys
import threading
import time
import webbrowser
from datetime import date
from pathlib import Path

from app.gestor.documentos.diccionario import generar_guia
from app.gestor.documentos.plantillas_base import construir_plantillas
from app.gestor.nucleo.errores import BastiumError, DatoInvalido, NoEncontrado
from app.gestor.plataforma.config import carpeta_datos_por_defecto
from app.gestor.plataforma.llaves import desde_clave_recuperacion
from app.gestor.plataforma.respaldo import restaurar
from app.gestor.sistema import Sistema, crear_sistema

registro = logging.getLogger("app.gestor")
PUERTO_POR_DEFECTO = 8765


def _vigilancia_periodica(
    carpeta: Path | None, detener: threading.Event, solo: str | None = None
) -> None:
    """Revisa al abrir y luego cada `intervalo_horas`; entrega eventos cada minuto.

    Usa su PROPIA conexión a la base (SQLite en modo WAL admite un escritor y lectores
    simultáneos): nunca comparte transacciones con la interfaz."""
    sistema = crear_sistema(carpeta, solo=solo)
    horas = int(sistema.config.valor("vigilancia", "intervalo_horas", 6))
    proxima = 0.0
    while not detener.is_set():
        try:
            sistema.respaldos.tarea_diaria()
            sistema.ctx.despachar()
            if sistema.vigilancia is not None and time.monotonic() >= proxima:
                sistema.vigilancia.revisar_todo()
                proxima = time.monotonic() + horas * 3600
        except Exception:  # la vigilancia nunca debe tumbar la aplicación
            registro.exception("Error en la vigilancia periódica")
        detener.wait(60)
    sistema.cerrar()


def iniciar(
    carpeta: Path | None, puerto: int, abrir_navegador: bool = True, solo: str | None = None
) -> None:
    import uvicorn

    from app.gestor.web.app import crear_app
    from app.gestor.web.seguridad import Llave

    sistema = crear_sistema(carpeta, solo=solo)
    llave = Llave()
    app = crear_app(sistema, llave)
    detener = threading.Event()
    hilo = threading.Thread(
        target=_vigilancia_periodica, args=(carpeta, detener, solo), daemon=True
    )
    hilo.start()
    url = f"http://127.0.0.1:{puerto}/?llave={llave.valor}"
    (sistema.config.carpeta / "ultima_sesion.url").write_text(url, encoding="utf-8")
    if abrir_navegador:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    print(f"Bastium está abierto en su navegador. Si no se abrió, use:\n{url}")
    try:
        uvicorn.run(app, host="127.0.0.1", port=puerto, log_level="warning", access_log=False)
    finally:
        detener.set()
        sistema.cerrar()


MARCA_DEMO = ".demostracion"
AVISO_SOLO_DEMO = (
    "El gestor de casos todavía solo funciona en modo demostración, con datos ficticios:\n"
    "    python -m app.gestor demo\n"
    "El uso con datos reales se habilita con el Sprint 131, bloque P\n"
    "(cifrado en reposo y permisos por rol; ADR-009 y ADR-010)."
)


def es_carpeta_demo(carpeta: Path | None) -> bool:
    return carpeta is not None and (Path(carpeta) / MARCA_DEMO).is_file()


def crear_demo(carpeta: Path) -> Path:
    """Copia de demostración con datos ficticios (nunca en la carpeta real del despacho)."""
    from app.gestor.motor import ParametrosManuales

    Path(carpeta).mkdir(parents=True, exist_ok=True)
    (Path(carpeta) / MARCA_DEMO).write_text(
        "Carpeta de demostración del gestor: solo datos ficticios.\n", encoding="utf-8"
    )
    sistema = crear_sistema(carpeta)
    try:
        if sistema.casos.listar(estado=None):
            return carpeta
        c = sistema.clientes
        cliente = c.crear(
            "Laura Ficticia Moreno",
            "1000000001",
            genero="F",
            telefono="3000000001",
            ciudad="Neiva",
            autoriza_datos=True,
            condicion_especial="Madre cabeza de hogar",
        )
        caso = sistema.casos.abrir_caso(
            cliente, "FAM_EJECUTIVO_ALIMENTOS", "Alimentos para Tomás (demostración)"
        )
        sistema.casos.agregar_parte(
            caso,
            "demandado",
            "Andrés Ejemplo Ruiz",
            genero="M",
            documento_numero="1000000002",
            direccion="Calle 1 # 2-3, Neiva",
        )
        sistema.casos.agregar_parte(
            caso, "alimentario", "Tomás Ejemplo Moreno", genero="M", fecha_nacimiento="2016-04-20"
        )
        sistema.casos.aplicar_datos(
            caso,
            {
                "ciudad_juzgado": "Neiva",
                "titulo_ejecutivo": "Acta de conciliación",
                "fecha_titulo": "2024-02-15",
                "autoridad_titulo": "Comisaría de Familia (ficticia)",
                "cuota_mensual": "350000",
                "dia_pago": "5",
                "tipo_reajuste": "Ninguno",
                "cuotas_adeudadas_desde": "2026-03-05",
            },
        )
        sistema.casos.agregar_hecho(
            caso,
            "El 15 de febrero de 2024 las partes conciliaron "
            "una cuota mensual de alimentos de $350.000.",
        )
        sistema.casos.agregar_hecho(caso, "Desde marzo de 2026 el demandado no paga la cuota.")
        sistema.casos.liquidar(caso, date.today(), parametros=ParametrosManuales())
        cliente2 = c.crear("Pedro Ficticio Lara", "1000000003", genero="M", autoriza_datos=True)
        peticion = sistema.casos.abrir_caso(
            cliente2, "CONST_DERECHO_PETICION", "Petición a la EPS (demostración)"
        )
        sistema.casos.aplicar_datos(
            peticion,
            {
                "ciudad_juzgado": "Neiva",
                "objeto_peticion": "Copia de la historia clínica.",
                "fecha_radicacion": date.today().isoformat(),
            },
        )
        sistema.casos.calcular_plazos_sustantivos(peticion)
    finally:
        sistema.cerrar()
    return carpeta


def _caso(sistema: Sistema, referencia: str) -> int:
    fila = sistema.ctx.conexion.execute(
        "SELECT id FROM casos WHERE codigo = ? OR CAST(id AS TEXT) = ?",
        (referencia.upper(), referencia),
    ).fetchone()
    if fila is None:
        raise NoEncontrado(f"No existe el caso {referencia}.")
    return int(fila["id"])


def _exigir(argumentos: list[str], cantidad: int, uso: str) -> None:
    if len(argumentos) < cantidad:
        raise DatoInvalido(f"Uso: python -m app.gestor {uso}")


def orden_formatos(sistema: Sistema, argumentos: list[str]) -> int:
    if sistema.documentos is None:
        print("El automatizador de documentos no está en esta licencia.")
        return 1
    registro_ = sistema.documentos.registro
    if argumentos:
        origen = Path(argumentos[0])
        registro_.carpeta.mkdir(parents=True, exist_ok=True)
        archivos = [origen] if origen.suffix.lower() == ".docx" else sorted(origen.glob("*.docx"))
        for archivo in archivos:
            destino = registro_.carpeta / archivo.name
            if archivo.resolve() != destino.resolve():
                shutil.copyfile(archivo, destino)
            meta = archivo.with_suffix(".json")
            if meta.exists():
                shutil.copyfile(meta, registro_.carpeta / meta.name)
    resultados = registro_.escanear_carpeta()
    if not resultados:
        print(f"No hay formatos .docx en {registro_.carpeta}.")
    for clave, informe in resultados:
        marca = "OK " if informe.valida else "!! "
        print(
            f"{marca}{clave}: {len(informe.variables)} variables, "
            f"{len(informe.secciones_ia)} secciones de IA"
        )
        for v in informe.desconocidas:
            print(f"     variable desconocida: {v}")
        for e in informe.errores:
            print(f"     error: {e}")
    print("Apruebe cada formato en Bastium → Plantillas antes de usarlo en un caso real.")
    return 0 if all(i.valida for _, i in resultados) else 2


def orden_guia(sistema: Sistema, argumentos: list[str]) -> int:
    destino = (
        Path(argumentos[0])
        if argumentos
        else sistema.config.carpeta / "GUIA_VARIABLES_FORMATOS.docx"
    )
    generar_guia(sistema.catalogo, destino)
    print(f"Guía de variables escrita en {destino}")
    return 0


def orden_diagnostico(sistema: Sistema, argumentos: list[str]) -> int:
    _exigir(argumentos, 1, "diagnostico <caso>")
    d = sistema.diagnostico.diagnosticar(_caso(sistema, argumentos[0]))
    print(f"Etapa: {d.etapa_nombre} · datos completos: {d.completitud} %")
    for p in d.preguntas[:10]:
        print(f"  falta: {p['pregunta']}")
    for doc in d.documentos:
        estado = "formato listo" if doc.formato_listo else "SIN FORMATO"
        print(f"  documento: {doc.titulo} · {estado} · generado: {doc.generado or 'no'}")
    if d.termino_mas_proximo:
        t = d.termino_mas_proximo
        print(f"  próximo término: {t['descripcion']} vence {t['vence']} ({t['semaforo']})")
    print(f"Siguiente paso: {d.siguiente_paso}")
    return 0


def orden_borrador(sistema: Sistema, argumentos: list[str]) -> int:
    _exigir(argumentos, 2, "borrador <caso> <formato> [--forzar]")
    if sistema.orquestador is None:
        print("El automatizador de documentos no está en esta licencia.")
        return 1
    r = sistema.orquestador.producir_y_enviar_borrador(
        _caso(sistema, argumentos[0]), argumentos[1], forzar="--forzar" in argumentos
    )
    sistema.ctx.despachar()
    for paso in r.pasos:
        print(f"· {paso}")
    for p in r.preguntas:
        print(f"  falta: {p['pregunta']}")
    if r.envio and r.envio.get("eml"):
        print(f"Correo listo para abrir: {r.envio['eml']}")
    return 0 if r.estado != "faltan_datos" else 3


def orden_importar(sistema: Sistema, argumentos: list[str]) -> int:
    _exigir(argumentos, 2, "importar-actuaciones <caso> <archivo>")
    if sistema.vigilancia is None:
        print("La vigilancia judicial no está en esta licencia.")
        return 1
    archivo = Path(argumentos[1])
    if not archivo.is_file():
        raise NoEncontrado(f"No existe el archivo de actuaciones: {archivo}")
    texto = archivo.read_text(encoding="utf-8-sig")
    resumen = sistema.vigilancia.importar(_caso(sistema, argumentos[0]), texto)
    sistema.ctx.despachar()
    print(
        f"Leídas {resumen['leidas']} · nuevas {resumen['nuevas']} · repetidas "
        f"{resumen['repetidas']}. Confírmelas en el caso para fijar términos."
    )
    return 0


def orden_calidad(sistema: Sistema, argumentos: list[str]) -> int:
    if sistema.calidad is None:
        print("El control de calidad no está en esta licencia.")
        return 1
    numeros = [a for a in argumentos if a.isdigit()]  # admite «calidad informe 90»
    dias = int(numeros[0]) if numeros else 30
    print(sistema.calidad.informe_markdown(sistema.calidad.periodo(dias)))
    return 0


ORDENES_SUITE = {
    "formatos": orden_formatos,
    "guia-formatos": orden_guia,
    "diagnostico": orden_diagnostico,
    "borrador": orden_borrador,
    "importar-actuaciones": orden_importar,
    "calidad": orden_calidad,
}


def orden_respaldos_configurar(sistema: Sistema, argumentos: list[str]) -> int:
    clave = sistema.respaldos.configurar()
    print(
        "Respaldos cifrados configurados. Esta es la CLAVE DE RECUPERACIÓN; no se volverá a "
        "mostrar:\n\n"
        f"    {clave}\n\n"
        "Imprímala o cópiela a mano y guárdela fuera del equipo (caja fuerte, notaría).\n"
        "Sin ella,"
        " los respaldos no se pueden abrir en otro equipo. El primer respaldo se hace ahora."
    )
    hecho = sistema.respaldos.respaldar_ahora()
    print(f"Respaldo: {hecho['ruta']}")
    return 0


def orden_respaldar(sistema: Sistema, argumentos: list[str]) -> int:
    hecho = sistema.respaldos.respaldar_ahora()
    sistema.ctx.despachar()
    print(f"Respaldo cifrado: {hecho['ruta']}\nHuella SHA-256: {hecho['huella']}")
    if hecho["segunda_copia"]:
        print(f"Segunda copia: {hecho['segunda_copia']}")
    elif hecho["error_segunda_copia"]:
        print(f"! {hecho['error_segunda_copia']}")
    return 0


def orden_probar_restauracion(sistema: Sistema, argumentos: list[str]) -> int:
    archivo = Path(argumentos[0]) if argumentos else None
    prueba = sistema.respaldos.probar_restauracion(archivo)
    sistema.ctx.despachar()
    print(f"Prueba de restauración {prueba['resultado']}: {prueba['detalle']}")
    return 0 if prueba["resultado"] == "correcta" else 1


def orden_restaurar(sistema: Sistema, argumentos: list[str]) -> int:
    _exigir(argumentos, 2, "restaurar <archivo .cifrado> <carpeta nueva>")
    archivo, carpeta = Path(argumentos[0]), Path(argumentos[1])
    if not archivo.is_file():
        raise NoEncontrado(f"No existe el respaldo {archivo}.")
    llave = sistema.respaldos.almacen.leer()
    if llave is None:
        import getpass

        llave = desde_clave_recuperacion(getpass.getpass("Clave de recuperación: "))
    r = restaurar(archivo, llave, carpeta)
    sistema.ctx.auditar("RESTAURACION", "respaldo", None, {"archivo": archivo.name})
    print(
        f"Restaurado en {r['carpeta']}: {r['archivos']} archivos con huella correcta, "
        f"{r['casos']} casos y {r['clientes']} clientes. Los datos en uso no se tocaron."
    )
    return 0


def _resumen_respaldos(sistema: Sistema) -> str:
    estado = sistema.respaldos.estado()
    if not estado["configurado"]:
        return "Respaldos: sin configurar (python -m app.gestor respaldos-configurar)"
    ultimo = estado["ultimo"]
    lineas = [
        f"Respaldos: en {estado['carpeta']}"
        + (f" y en {estado['segunda_carpeta']}" if estado["segunda_carpeta"] else ""),
        f"  último: {ultimo['creado_en'] if ultimo else 'ninguno todavía'}",
        f"  próxima prueba de restauración: {estado['proxima_prueba'].isoformat()}"
        + (" (VENCIDA)" if estado["prueba_vencida"] else ""),
    ]
    return "\n".join(lineas)


def orden_clave_temporal(sistema: Sistema, argumentos: list[str]) -> int:
    """Recuperación del acceso desde el propio equipo (quien abre la terminal con la cuenta del
    despacho ya tiene los datos en sus manos): actúa como el administrador principal."""
    usuario_id = int(argumentos[0]) if argumentos else 1
    usuario = sistema.usuarios.obtener(usuario_id)
    clave = sistema.usuarios.asignar_temporal(usuario_id)
    print(f"Contraseña temporal de {usuario['nombre']} (se muestra una sola vez):")
    print(f"\n  {clave}\n")
    print("Al entrar con ella, Bastium pedirá cambiarla por una propia.")
    return 0


ORDENES_RESPALDO = {
    "respaldos-configurar": orden_respaldos_configurar,
    "respaldar": orden_respaldar,
    "probar-restauracion": orden_probar_restauracion,
    "restaurar": orden_restaurar,
    "clave-temporal": orden_clave_temporal,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.gestor", description="Bastium · gestión jurídica"
    )
    parser.add_argument(
        "orden",
        nargs="?",
        default="iniciar",
        choices=[
            "iniciar",
            "app",
            "demo",
            "vigilar",
            "respaldar",
            "respaldos-configurar",
            "probar-restauracion",
            "restaurar",
            "clave-temporal",
            "plantillas",
            "formatos",
            "guia-formatos",
            "diagnostico",
            "borrador",
            "importar-actuaciones",
            "calidad",
            "estado",
        ],
    )
    parser.add_argument("argumentos", nargs="*")
    parser.add_argument("--datos", type=Path, help="carpeta de datos (por defecto la del usuario)")
    parser.add_argument("--puerto", type=int, default=PUERTO_POR_DEFECTO)
    parser.add_argument("--sin-navegador", action="store_true")
    args = parser.parse_args(argv)
    carpeta = args.datos
    if args.orden != "demo" and not es_carpeta_demo(carpeta):
        # Hasta el bloque P ninguna orden toca la carpeta real del despacho (decisión de José,
        # 08/12/2026): solo la demostración o una carpeta creada por ella.
        print(AVISO_SOLO_DEMO)
        return 2
    if args.orden == "demo":
        carpeta = crear_demo(carpeta or carpeta_datos_por_defecto().with_name("Bastium-demo"))
        iniciar(carpeta, args.puerto, not args.sin_navegador)
        return 0
    if args.orden == "iniciar":
        iniciar(carpeta, args.puerto, not args.sin_navegador)
        return 0
    if args.orden == "app":
        if not args.argumentos:
            print(
                "Uso: python -m app.gestor app <casos|clientes|documentos|verificador|"
                "vigilancia|conocimiento|calidad|calculos>"
            )
            return 1
        try:
            iniciar(carpeta, args.puerto, not args.sin_navegador, solo=args.argumentos[0])
        except BastiumError as exc:
            print(f"Error: {exc.mensaje}")
            return 1
        return 0
    sistema = crear_sistema(carpeta)
    try:
        return _ejecutar(sistema, args)
    except BastiumError as exc:
        print(f"Error: {exc.mensaje}")
        return 1
    finally:
        sistema.cerrar()


def _ejecutar(sistema: Sistema, args: argparse.Namespace) -> int:
    if args.orden == "vigilar":
        if sistema.vigilancia is None:
            print("La vigilancia judicial no está en esta licencia.")
            return 1
        print(sistema.vigilancia.revisar_todo())
        sistema.ctx.despachar()
    elif args.orden in ORDENES_SUITE:
        return ORDENES_SUITE[args.orden](sistema, args.argumentos)
    elif args.orden in ORDENES_RESPALDO:
        return ORDENES_RESPALDO[args.orden](sistema, args.argumentos)
    elif args.orden == "plantillas":
        hechas = construir_plantillas(sistema.config.carpeta_plantillas)
        print(f"Plantillas creadas: {len(hechas)} (las editadas por el despacho no cambian).")
    elif args.orden == "estado":
        bd = sistema.ctx.conexion
        print(f"Carpeta de datos: {sistema.config.carpeta}")
        print(f"Módulos: {', '.join(sorted(sistema.config.modulos))}")
        for e in sistema.errores_licencia:
            print(f"  ! {e}")
        proveedores = sorted(sistema.enrutador.proveedores) if sistema.enrutador else []
        print("IA: " + (", ".join(proveedores) or "sin proveedores (modo determinista)"))
        for tabla in ("clientes", "casos", "terminos", "documentos", "corpus_documentos"):
            print(f"{tabla}: {bd.execute(f'SELECT COUNT(*) FROM {tabla}').fetchone()[0]}")
        print(_resumen_respaldos(sistema))
        activo = sistema.usuarios.acceso_activo()
        print(
            "Acceso con contraseña: "
            + ("activo" if activo else "sin activar (Ajustes → Acceso con contraseña)")
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
