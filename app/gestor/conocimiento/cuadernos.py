"""Puente con NotebookLM (ADR-013).

NotebookLM no ofrece API para cuentas personales; la API de NotebookLM Enterprise es de pago y
exige Google Cloud. El puente, por eso, es de ida y vuelta sin servicios intermedios:

1. `exportar_coleccion`: arma una carpeta con las fuentes de un área, un índice con la huella
   de cada archivo y las instrucciones de respuesta para pegar en el cuaderno.
2. `preparar_pregunta`: redacta la consulta del caso, seudonimizada (sin nombres ni
   documentos), lista para pegar en el cuaderno.
3. `registrar_respuesta`: guarda lo que respondió el cuaderno y comprueba cada cita contra el
   corpus local; lo que no se pueda comprobar queda marcado.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from app.gestor.agentes.privacidad import Seudonimizador
from app.gestor.conocimiento import citas
from app.gestor.conocimiento.corpus import Corpus
from app.gestor.nucleo.huella import json_canonico
from app.gestor.plataforma.bd import transaccion

INSTRUCCIONES_CUADERNO = """\
Instrucciones para el cuaderno (péguelas en «Personalizar» o al inicio de cada consulta):

Responde como abogado colombiano riguroso. Usa SOLO las fuentes de este cuaderno.
Cada afirmación jurídica debe citar la norma y el artículo exactos (por ejemplo,
«Código General del Proceso, art. 422») o la sentencia con su número (por ejemplo,
«T-406 de 1992»). Si las fuentes no responden la pregunta, dilo expresamente y
señala qué fuente falta. No hagas cálculos de dinero ni de fechas: Bastium los hace.
Los marcadores como [PERSONA_1] son datos protegidos del cliente: consérvalos.
"""


def exportar_coleccion(corpus: Corpus, coleccion: str, destino: Path) -> Path:
    carpeta = destino / f"cuaderno-{coleccion}"
    carpeta.mkdir(parents=True, exist_ok=True)
    filas = [
        "| Referencia | Título | Tipo | Verificado | Huella SHA-256 | Fuente |",
        "|---|---|---|---|---|---|",
    ]
    for doc in corpus.documentos(coleccion):
        origen = Path(str(doc["ruta"]))
        nombre = f"{doc['referencia']}{origen.suffix}"
        if origen.exists():
            shutil.copyfile(origen, carpeta / nombre)
        filas.append(
            f"| {doc['referencia']} | {doc['titulo']} | {doc['tipo']} | "
            f"{'sí' if doc['verificado'] else 'no'} | {doc['huella']} | "
            f"{doc['fuente_url'] or ''} |"
        )
    (carpeta / "INDICE.md").write_text("\n".join(filas) + "\n", encoding="utf-8")
    (carpeta / "INSTRUCCIONES.md").write_text(INSTRUCCIONES_CUADERNO, encoding="utf-8")
    return carpeta


def preparar_pregunta(paquete: dict[str, Any], pregunta: str) -> str:
    """Consulta para el cuaderno con los hechos del caso, sin datos personales."""
    nombres = [p["nombre"] for p in paquete.get("partes", [])]
    oculto = Seudonimizador(nombres)
    hechos = "\n".join(f"{i}. {h}" for i, h in enumerate(paquete.get("hechos", []), 1))
    terminos = "\n".join(
        f"- {t['descripcion']}: vence {t['vence']} ({t['norma']})"
        for t in paquete.get("terminos_abiertos", [])
    )
    texto = (
        f"Proceso: {paquete['proceso']['nombre']} ({paquete['proceso']['via']}).\n"
        f"Etapa: {paquete['etapa']}. Nuestro cliente es {paquete['rol_cliente']}.\n\n"
        f"Hechos:\n{hechos or 'Sin hechos registrados.'}\n\n"
        f"Plazos ya calculados por Bastium (no recalcular):\n{terminos or 'Ninguno.'}\n\n"
        f"Pregunta: {pregunta}"
    )
    return oculto.ocultar(texto)


def registrar_respuesta(
    corpus: Corpus, coleccion: str, pregunta: str, respuesta: str, caso_id: int | None = None
) -> dict[str, Any]:
    """Guarda la respuesta del cuaderno y el estado de cada cita que contiene."""
    revision = []
    for cita in citas.encontrar(respuesta):
        estado, fragmento = corpus.estado_cita(cita)
        revision.append(
            {
                "cita": cita.texto,
                "clave": cita.clave,
                "estado": estado,
                "fragmento": fragmento.etiqueta if fragmento else None,
            }
        )
    with transaccion(corpus.ctx.conexion):
        cursor = corpus.ctx.conexion.execute(
            "INSERT INTO notas_cuaderno (coleccion, caso_id, pregunta, respuesta, origen,"
            " citas_json, creado_en) VALUES (?,?,?,?,?,?,?)",
            (
                coleccion,
                caso_id,
                pregunta,
                respuesta,
                "notebooklm",
                json_canonico(revision),
                corpus.ctx.ahora_iso(),
            ),
        )
    return {
        "id": int(cursor.lastrowid),
        "citas": revision,
        "sin_respaldo": [
            r for r in revision if r["estado"] in ("NO_ENCONTRADA", "ARTICULO_INEXISTENTE")
        ],
    }


def notas(corpus: Corpus, caso_id: int | None = None) -> list[dict[str, Any]]:
    sql, args = "SELECT * FROM notas_cuaderno", ()
    if caso_id is not None:
        sql, args = sql + " WHERE caso_id = ?", (caso_id,)
    return [
        dict(f) | {"citas": json.loads(f["citas_json"])}
        for f in corpus.ctx.conexion.execute(sql + " ORDER BY id DESC", args)
    ]
