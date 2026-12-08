"""Todo módulo del código debe poder alcanzarse desde la aplicación o desde un script.

Se recorren los imports desde los puntos de entrada (`main.py`, `BASTIUM.pyw` y `scripts/`). Un
módulo que solo importan las pruebas no cuenta como usado: así se encontró el código muerto que se
borró en la reorganización de `tests/` (2026-12-08).

`SIN_CONECTAR` congela los módulos que hoy no se alcanzan. Muchos son cálculos del motor ya listos
cuya pantalla todavía no existe. La lista solo puede achicarse:
- un módulo nuevo que nadie usa hace fallar la prueba; si es un cálculo cuya pantalla llegará en
  otra tarjeta, agrégalo aquí con el número de esa tarjeta;
- un módulo de la lista que ya se conectó o se borró también la hace fallar, para sacarlo de aquí.
"""

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

SIN_CONECTAR = {
    # Cálculos del motor listos, con su tarjeta (la que les pondrá pantalla o los conectará).
    "app.domain.radicado",  # #64: plataforma (radicado de 23 dígitos, parche del 17-nov)
    "app.engine.civil.lucro_cesante_actuarial",  # #29: lucro cesante actuarial
    "app.engine.indexation.historical_dtf",  # #16: serie DTF del Banco de la República
    "app.engine.interest.condena_administrativa_dtf",  # #16: interés DTF en condenas al Estado
    "app.engine.labor.aportes_por_periodo",  # #80: falta su pantalla (Sprint 131-F)
    "app.engine.labor.calculo_actuarial",  # #21: cálculo actuarial (Decreto 1296 de 2022)
    "app.engine.labor.contrato_realidad",  # #25: contrato realidad
    "app.engine.labor.ibl",  # #19: IBL indexado para el retroactivo pensional
    "app.engine.labor.prescripcion_laboral",  # #80: falta su pantalla (Sprint 131-F)
    "app.engine.labor.retroactivo_pensional",  # #19: retroactivo y reliquidación pensional
    "app.engine.labor.tablas_actuariales",  # #21: tablas del Decreto 1296 de 2022
    "app.engine.labor.vigencia_pensional",  # #13: vigencia de leyes pensionales por año
    "app.engine.temporal.ley_aplicable",  # #12: ley procesal aplicable a un término
    "app.engine.temporal.notificacion",  # #12: notificación por mensaje de datos
    "app.engine.temporal.schedulers.civil",  # #28: responsabilidad civil extracontractual
    "app.engine.temporal.terminos",  # #8: reloj de términos procesales (calendario propio)
    # Un paquete entero que todavía no tiene punto de entrada se anota con ".*" y su tarjeta.
    "app.gestor.*",  # #64: gestor de casos del despacho, se integra por fases (ADR-010)
}


def _modulos() -> dict[str, Path]:
    modulos = {}
    for patron in ("app/**/*.py", "database/**/*.py", "config/*.py"):
        for archivo in RAIZ.glob(patron):
            if "__pycache__" in archivo.parts:
                continue
            partes = list(archivo.relative_to(RAIZ).with_suffix("").parts)
            if partes[-1] == "__init__":
                partes = partes[:-1]
            modulos[".".join(partes)] = archivo
    return modulos


def _importados(archivo: Path, modulos: dict[str, Path]) -> set[str]:
    nombres = set()
    for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Import):
            nombres |= {a.name for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            nombres.add(nodo.module)
            # `from paquete import submodulo` también carga el submódulo.
            nombres |= {f"{nodo.module}.{a.name}" for a in nodo.names}
    alcanzados = set()
    for nombre in nombres:
        partes = nombre.split(".")
        # Importar a.b.c ejecuta también los paquetes a y a.b.
        for i in range(1, len(partes) + 1):
            candidato = ".".join(partes[:i])
            if candidato in modulos:
                alcanzados.add(candidato)
    return alcanzados


def modulos_sin_alcanzar() -> set[str]:
    modulos = _modulos()
    entradas = [RAIZ / "main.py", RAIZ / "BASTIUM.pyw"]
    entradas += sorted(RAIZ.glob("scripts/*.py"))
    pendientes = [m for e in entradas for m in _importados(e, modulos)]
    vistos = set()
    while pendientes:
        modulo = pendientes.pop()
        if modulo not in vistos:
            vistos.add(modulo)
            pendientes += _importados(modulos[modulo], modulos)
    return set(modulos) - vistos


def _cubierto(modulo: str) -> bool:
    if modulo in SIN_CONECTAR:
        return True
    return any(
        p.endswith(".*") and (modulo == p[:-2] or modulo.startswith(p[:-1])) for p in SIN_CONECTAR
    )


def test_no_aparecen_modulos_nuevos_sin_usar():
    nuevos = sorted(m for m in modulos_sin_alcanzar() if not _cubierto(m))
    assert not nuevos, (
        "Módulos que ni la aplicación ni los scripts importan (solo las pruebas, o nadie). "
        "Conéctalos, bórralos, o si su pantalla llega en otra tarjeta agrégalos a SIN_CONECTAR "
        f"con el número de esa tarjeta: {nuevos}"
    )


def test_la_lista_de_modulos_sin_conectar_esta_al_dia():
    sin_alcanzar = modulos_sin_alcanzar()
    sobrantes = sorted(
        p
        for p in SIN_CONECTAR
        if (
            not any(m == p[:-2] or m.startswith(p[:-1]) for m in sin_alcanzar)
            if p.endswith(".*")
            else p not in sin_alcanzar
        )
    )
    assert not sobrantes, (
        "Estos módulos ya se usan o ya no existen: sácalos de SIN_CONECTAR para que la lista "
        f"solo tenga pendientes reales: {sobrantes}"
    )
