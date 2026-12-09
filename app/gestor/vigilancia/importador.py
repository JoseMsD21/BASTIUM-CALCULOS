"""Importación manual de actuaciones: cuando el portal falla, cambia de contrato o pide
CAPTCHA, el abogado descarga o copia la tabla de la Consulta de Procesos y la sube aquí.

Formatos aceptados (se detectan solos):
- JSON con la forma de la API (`{"actuaciones": [...]}` o una lista de actuaciones);
- CSV o TSV con encabezados (Fecha de Actuación, Actuación, Anotación…);
- texto pegado desde la tabla del portal: cada línea empieza por una fecha.
Todo entra como actuación PROPUESTA: nada nace confirmado.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import date

from app.gestor.nucleo.errores import DatoInvalido
from app.gestor.nucleo.huella import huella_texto
from app.gestor.nucleo.texto import normalizar
from app.gestor.vigilancia.rama_judicial import ActuacionPortal, interpretar_actuaciones

_FECHA = re.compile(r"^\s*(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|\d{1,2}-\d{1,2}-\d{4})")
_COLUMNAS = {
    "fecha": ("fecha de actuacion", "fecha actuacion", "fecha"),
    "actuacion": ("actuacion", "descripcion", "tipo"),
    "anotacion": ("anotacion", "observacion", "detalle"),
    "fecha_inicial": ("fecha inicia termino", "fecha inicial", "inicia termino"),
    "fecha_final": ("fecha finaliza termino", "fecha final", "finaliza termino"),
}


def _leer_fecha(texto: str) -> date | None:
    texto = texto.strip()[:10]
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
            return date.fromisoformat(texto)
        m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", texto)
        if m:
            return date(int(m[3]), int(m[2]), int(m[1]))
    except ValueError:
        return None
    return None


def _id(fecha: date, actuacion: str, anotacion: str) -> str:
    return "imp:" + huella_texto(f"{fecha.isoformat()}|{actuacion}|{anotacion}")[:16]


def _desde_csv(texto: str) -> list[ActuacionPortal]:
    muestra = texto[:2000]
    separador = (
        "\t"
        if muestra.count("\t") > muestra.count(";")
        else (";" if muestra.count(";") > muestra.count(",") else ",")
    )
    lector = csv.reader(io.StringIO(texto), delimiter=separador)
    filas = [f for f in lector if any(c.strip() for c in f)]
    if len(filas) < 2:
        return []
    encabezado = [normalizar(c) for c in filas[0]]
    indices: dict[str, int] = {}
    for campo, nombres in _COLUMNAS.items():
        for nombre in nombres:
            if nombre in encabezado and campo not in indices:
                indices[campo] = encabezado.index(nombre)
                break
    if "fecha" not in indices or "actuacion" not in indices:
        return []
    salida = []
    for fila in filas[1:]:

        def celda(campo: str, fila: list[str] = fila) -> str:
            i = indices.get(campo)
            return fila[i].strip() if i is not None and i < len(fila) else ""

        fecha = _leer_fecha(celda("fecha"))
        if fecha is None or not celda("actuacion"):
            continue
        salida.append(
            ActuacionPortal(
                _id(fecha, celda("actuacion"), celda("anotacion")),
                fecha,
                celda("actuacion"),
                celda("anotacion"),
                False,
                fecha_inicial=_leer_fecha(celda("fecha_inicial")),
                fecha_final=_leer_fecha(celda("fecha_final")),
            )
        )
    return salida


def _desde_texto(texto: str) -> list[ActuacionPortal]:
    """Líneas pegadas: «fecha  actuación  anotación…» (tabuladores o 2+ espacios)."""
    salida = []
    for linea in texto.splitlines():
        m = _FECHA.match(linea)
        if not m or (fecha := _leer_fecha(m.group(1))) is None:
            continue
        resto = [c.strip() for c in re.split(r"\t|\s{2,}", linea[m.end() :]) if c.strip()]
        # Si la tabla trae otra fecha (la de registro) justo después, se omite.
        while resto and _leer_fecha(resto[0]):
            resto.pop(0)
        if not resto:
            continue
        actuacion, anotacion = resto[0], " ".join(resto[1:])
        salida.append(
            ActuacionPortal(_id(fecha, actuacion, anotacion), fecha, actuacion, anotacion, False)
        )
    return salida


def interpretar(contenido: str) -> list[ActuacionPortal]:
    texto = contenido.lstrip("﻿").strip()
    if not texto:
        raise DatoInvalido("El archivo o texto está vacío.")
    if texto[0] in "[{":
        try:
            datos = json.loads(texto)
        except json.JSONDecodeError as exc:
            raise DatoInvalido(f"JSON ilegible: {exc.msg} (línea {exc.lineno}).") from exc
        actuaciones = interpretar_actuaciones(
            {"actuaciones": datos} if isinstance(datos, list) else datos
        )
    else:
        actuaciones = _desde_csv(texto) or _desde_texto(texto)
    if not actuaciones:
        raise DatoInvalido(
            "No se reconoció ninguna actuación. Use el JSON o el CSV de la "
            "Consulta de Procesos, o pegue la tabla con la fecha al inicio."
        )
    return sorted(actuaciones, key=lambda a: (a.fecha, a.cons_actuacion))
