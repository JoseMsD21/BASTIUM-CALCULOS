"""Lanzador de la suite: `python -m bastium [orden]`.

Órdenes:
  (ninguna) | iniciar   abre Bastium en el navegador y vigila los expedientes en segundo plano
  demo                  igual, con una copia de demostración y datos ficticios
  vigilar               revisa todos los expedientes una vez y termina (para tareas programadas)
  respaldar [destino]   copia de seguridad con manifiesto de huellas
  plantillas            reconstruye las plantillas base que falten en la carpeta de datos
  estado                resumen: carpeta, módulos, IA y conteos
"""

from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
import webbrowser
from datetime import date
from pathlib import Path

from bastium.documentos.plantillas_base import construir_plantillas
from bastium.plataforma.config import carpeta_datos_por_defecto
from bastium.plataforma.respaldo import respaldar
from bastium.sistema import crear_sistema

registro = logging.getLogger("bastium")
PUERTO_POR_DEFECTO = 8765


def _vigilancia_periodica(carpeta: Path | None, detener: threading.Event) -> None:
    """Revisa al abrir y luego cada `intervalo_horas`; entrega eventos cada minuto.

    Usa su PROPIA conexión a la base (SQLite en modo WAL admite un escritor y lectores
    simultáneos): nunca comparte transacciones con la interfaz."""
    sistema = crear_sistema(carpeta)
    horas = int(sistema.config.valor("vigilancia", "intervalo_horas", 6))
    proxima = 0.0
    while not detener.is_set():
        try:
            sistema.ctx.despachar()
            if sistema.vigilancia is not None and time.monotonic() >= proxima:
                sistema.vigilancia.revisar_todo()
                proxima = time.monotonic() + horas * 3600
        except Exception:  # la vigilancia nunca debe tumbar la aplicación
            registro.exception("Error en la vigilancia periódica")
        detener.wait(60)
    sistema.cerrar()


def iniciar(carpeta: Path | None, puerto: int, abrir_navegador: bool = True) -> None:
    import uvicorn

    from bastium.web.app import crear_app
    from bastium.web.seguridad import Llave

    sistema = crear_sistema(carpeta)
    llave = Llave()
    app = crear_app(sistema, llave)
    detener = threading.Event()
    hilo = threading.Thread(target=_vigilancia_periodica, args=(carpeta, detener), daemon=True)
    hilo.start()
    url = f"http://127.0.0.1:{puerto}/?llave={llave.valor}"
    (sistema.config.carpeta / "ultima_sesion.url").write_text(url, encoding="utf-8")
    if abrir_navegador:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    print(f"Bastium está abierto en su navegador. Si no se abrió, use:\n{url}")
    try:
        uvicorn.run(app, host="127.0.0.1", port=puerto, log_level="warning",
                    access_log=False)
    finally:
        detener.set()
        sistema.cerrar()


def crear_demo(carpeta: Path) -> Path:
    """Copia de demostración con datos ficticios (nunca en la carpeta real del despacho)."""
    from bastium.motor import ParametrosManuales

    sistema = crear_sistema(carpeta)
    try:
        if sistema.casos.listar(estado=None):
            return carpeta
        c = sistema.clientes
        cliente = c.crear("Laura Ficticia Moreno", "1000000001", genero="F",
                          telefono="3000000001", ciudad="Neiva", autoriza_datos=True,
                          condicion_especial="Madre cabeza de hogar")
        caso = sistema.casos.abrir_caso(cliente, "FAM_EJECUTIVO_ALIMENTOS",
                                        "Alimentos para Tomás (demostración)")
        sistema.casos.agregar_parte(caso, "demandado", "Andrés Ejemplo Ruiz", genero="M",
                                    documento_numero="1000000002",
                                    direccion="Calle 1 # 2-3, Neiva")
        sistema.casos.agregar_parte(caso, "alimentario", "Tomás Ejemplo Moreno", genero="M",
                                    fecha_nacimiento="2016-04-20")
        sistema.casos.aplicar_datos(caso, {
            "ciudad_juzgado": "Neiva", "titulo_ejecutivo": "Acta de conciliación",
            "fecha_titulo": "2024-02-15", "autoridad_titulo": "Comisaría de Familia (ficticia)",
            "cuota_mensual": "350000", "dia_pago": "5", "tipo_reajuste": "Ninguno",
            "cuotas_adeudadas_desde": "2026-03-05"})
        sistema.casos.agregar_hecho(caso, "El 15 de febrero de 2024 las partes conciliaron "
                                    "una cuota mensual de alimentos de $350.000.")
        sistema.casos.agregar_hecho(caso, "Desde marzo de 2026 el demandado no paga la cuota.")
        sistema.casos.liquidar(caso, date.today(), parametros=ParametrosManuales())
        cliente2 = c.crear("Pedro Ficticio Lara", "1000000003", genero="M",
                           autoriza_datos=True)
        peticion = sistema.casos.abrir_caso(cliente2, "CONST_DERECHO_PETICION",
                                            "Petición a la EPS (demostración)")
        sistema.casos.aplicar_datos(peticion, {
            "ciudad_juzgado": "Neiva", "objeto_peticion": "Copia de la historia clínica.",
            "fecha_radicacion": date.today().isoformat()})
        sistema.casos.calcular_plazos_sustantivos(peticion)
    finally:
        sistema.cerrar()
    return carpeta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bastium", description="Bastium · gestión jurídica")
    parser.add_argument("orden", nargs="?", default="iniciar",
                        choices=["iniciar", "demo", "vigilar", "respaldar", "plantillas",
                                 "estado"])
    parser.add_argument("destino", nargs="?")
    parser.add_argument("--datos", type=Path, help="carpeta de datos (por defecto la del usuario)")
    parser.add_argument("--puerto", type=int, default=PUERTO_POR_DEFECTO)
    parser.add_argument("--sin-navegador", action="store_true")
    args = parser.parse_args(argv)
    carpeta = args.datos
    if args.orden == "demo":
        carpeta = crear_demo(carpeta or carpeta_datos_por_defecto().with_name("Bastium-demo"))
        iniciar(carpeta, args.puerto, not args.sin_navegador)
        return 0
    if args.orden == "iniciar":
        iniciar(carpeta, args.puerto, not args.sin_navegador)
        return 0
    sistema = crear_sistema(carpeta)
    try:
        if args.orden == "vigilar":
            if sistema.vigilancia is None:
                print("La vigilancia judicial no está en esta licencia.")
                return 1
            print(sistema.vigilancia.revisar_todo())
            sistema.ctx.despachar()
        elif args.orden == "respaldar":
            destino = Path(args.destino) if args.destino else sistema.config.carpeta_respaldos
            print(respaldar(sistema.ctx.conexion, sistema.config.carpeta, destino,
                            sistema.ctx.reloj))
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
    finally:
        sistema.cerrar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
