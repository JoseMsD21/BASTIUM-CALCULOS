"""Sincroniza el tablero Kanban (GitHub Projects #1) con lo que pasa en issues y PR.

Lo ejecuta el flujo .github/workflows/sincronizar-tablero.yml
(ver docs/equipo/FLUJO_DE_TRABAJO.md, "Sincronización").

- Modo "evento": según el evento de GitHub (issue asignado, PR abierto con `Closes #N`,
  etiqueta de bloqueo, PR integrado...) mueve la tarjeta a su columna y deja en el issue la
  etiqueta `estado:<columna>`.
- Modo "espejo" (programado): copia la columna actual de cada tarjeta abierta a su etiqueta
  `estado:<columna>`, para que quien mueve tarjetas a mano también quede reflejado en el issue.

Las funciones `decidir` y `etiqueta_de_estado` son puras y tienen pruebas
(tests/scripts/test_sincronizar_tablero.py); lo que habla con GitHub está aislado en las
funciones con prefijo `_api`.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request

PROYECTO = "PVT_kwHOC0Cgos4BsST3"
CAMPO_ESTADO = "PVTSSF_lAHOC0Cgos4BsST3zhqhJjs"
OPCIONES = {
    "Backlog": "de308994",
    "Listo": "a421d883",
    "En progreso": "4ed633bf",
    "En revisión": "c63c6509",
    "Bloqueado": "bdcfb3b1",
}
# Desde el 2026-12-08 el tablero no tiene columna "Hecho": lo terminado se ARCHIVA (sigue
# visible en "Archived items" de GitHub Projects) y su sprint pasa a
# docs/plan/Sprints-Terminados.md.
ARCHIVAR = "Archivar"
ETIQUETAS_ESTADO = {
    "Backlog": "estado:backlog",
    "Listo": "estado:listo",
    "En progreso": "estado:en-progreso",
    "En revisión": "estado:en-revision",
    "Bloqueado": "estado:bloqueado",
}
ESTADO_DE_ETIQUETA = {v: k for k, v in ETIQUETAS_ESTADO.items()}
ETIQUETAS_BLOQUEO = {"bloqueado-abogado", "decision-jose", "decision-equipo", "dato-externo"}
_CIERRA = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)", re.IGNORECASE)


def issues_que_cierra(texto: str | None) -> list[int]:
    """Números de issue que un PR cierra con `Closes #N` (o Fixes/Resolves), sin repetir."""
    vistos: list[int] = []
    for numero in (int(n) for n in _CIERRA.findall(texto or "")):
        if numero not in vistos:
            vistos.append(numero)
    return vistos


def etiqueta_de_estado(estado: str) -> str | None:
    """Etiqueta `estado:*` de una columna (una tarjeta archivada no lleva: el issue ya está
    cerrado)."""
    return ETIQUETAS_ESTADO.get(estado)


def decidir(evento: str, payload: dict) -> list[tuple[int, str]]:
    """Qué issues mover y a qué columna según el evento: lista de (número de issue, columna)."""
    accion = payload.get("action")
    if evento == "issues":
        issue = payload.get("issue") or {}
        numero = issue.get("number")
        if numero is None:
            return []
        if accion == "closed":
            return [(numero, ARCHIVAR)]
        if accion == "reopened":
            return [(numero, "Listo")]
        if accion == "assigned" and issue.get("state") == "open":
            return [(numero, "En progreso")]
        if accion == "labeled":
            nombre = (payload.get("label") or {}).get("name", "")
            if nombre in ETIQUETAS_BLOQUEO:
                return [(numero, "Bloqueado")]
            if nombre in ESTADO_DE_ETIQUETA:
                return [(numero, ESTADO_DE_ETIQUETA[nombre])]
        return []
    if evento == "pull_request":
        pr = payload.get("pull_request") or {}
        cerrados = issues_que_cierra(pr.get("body"))
        if accion in ("opened", "reopened", "ready_for_review"):
            return [(n, "En revisión") for n in cerrados]
        if accion == "closed" and pr.get("merged"):
            return [(n, ARCHIVAR) for n in cerrados]
        if accion == "labeled":
            nombre = (payload.get("label") or {}).get("name", "")
            if nombre == "cambios-solicitados":
                return [(n, "En progreso") for n in cerrados]
            if nombre in ETIQUETAS_BLOQUEO:
                return [(n, "Bloqueado") for n in cerrados]
        if accion == "unlabeled":
            nombre = (payload.get("label") or {}).get("name", "")
            if nombre == "cambios-solicitados" or nombre in ETIQUETAS_BLOQUEO:
                return [(n, "En revisión") for n in cerrados]
        return []
    return []


# --- Acceso a GitHub (no se prueba en la suite: necesita token) ---------------------------


def _api_graphql(token: str, consulta: str, variables: dict) -> dict:
    datos = json.dumps({"query": consulta, "variables": variables}).encode()
    pedido = urllib.request.Request(
        "https://api.github.com/graphql",
        data=datos,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(pedido) as respuesta:
        cuerpo = json.load(respuesta)
    if cuerpo.get("errors"):
        raise RuntimeError(cuerpo["errors"])
    return cuerpo["data"]


def _api_rest(token: str, metodo: str, ruta: str, datos: dict | list | None = None):
    pedido = urllib.request.Request(
        f"https://api.github.com{ruta}",
        data=None if datos is None else json.dumps(datos).encode(),
        method=metodo,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(pedido) as respuesta:
        texto = respuesta.read()
    return json.loads(texto) if texto else None


def _api_mover(token: str, repo: str, numero: int, estado: str) -> None:
    issue = _api_rest(token, "GET", f"/repos/{repo}/issues/{numero}")
    agregado = _api_graphql(
        token,
        "mutation($p:ID!,$c:ID!){addProjectV2ItemById(input:{projectId:$p,contentId:$c})"
        "{item{id isArchived}}}",
        {"p": PROYECTO, "c": issue["node_id"]},
    )["addProjectV2ItemById"]["item"]
    item = agregado["id"]
    etiquetas = [e["name"] for e in issue.get("labels", [])]
    if estado == ARCHIVAR:
        if not agregado.get("isArchived"):
            _api_graphql(
                token,
                "mutation($p:ID!,$i:ID!){archiveProjectV2Item(input:{projectId:$p,itemId:$i})"
                "{item{id}}}",
                {"p": PROYECTO, "i": item},
            )
        _api_poner_etiqueta(token, repo, numero, etiquetas, estado)
        return
    if agregado.get("isArchived"):  # issue reabierto: la tarjeta vuelve al tablero
        _api_graphql(
            token,
            "mutation($p:ID!,$i:ID!){unarchiveProjectV2Item(input:{projectId:$p,itemId:$i})"
            "{item{id}}}",
            {"p": PROYECTO, "i": item},
        )
    _api_graphql(
        token,
        "mutation($p:ID!,$i:ID!,$f:ID!,$o:String!){updateProjectV2ItemFieldValue(input:{projectId:$p,"
        "itemId:$i,fieldId:$f,value:{singleSelectOptionId:$o}}){projectV2Item{id}}}",
        {"p": PROYECTO, "i": item, "f": CAMPO_ESTADO, "o": OPCIONES[estado]},
    )
    _api_poner_etiqueta(token, repo, numero, etiquetas, estado)


def _api_poner_etiqueta(
    token: str, repo: str, numero: int, actuales: list[str], estado: str
) -> None:
    deseada = etiqueta_de_estado(estado)
    for nombre in actuales:
        if nombre.startswith("estado:") and nombre != deseada:
            _api_rest(token, "DELETE", f"/repos/{repo}/issues/{numero}/labels/{nombre}")
    if deseada and deseada not in actuales:
        _api_rest(token, "POST", f"/repos/{repo}/issues/{numero}/labels", {"labels": [deseada]})


def _api_espejo(token: str, repo: str) -> None:
    consulta = (
        "query($p:ID!,$c:String){node(id:$p){... on ProjectV2{items(first:100,after:$c){"
        "pageInfo{hasNextPage endCursor} nodes{fieldValueByName(name:\"Status\"){"
        "... on ProjectV2ItemFieldSingleSelectValue{name}} content{... on Issue{number state "
        "repository{nameWithOwner} labels(first:30){nodes{name}}}}}}}}}"
    )
    cursor = None
    while True:
        datos = _api_graphql(token, consulta, {"p": PROYECTO, "c": cursor})["node"]["items"]
        for nodo in datos["nodes"]:
            contenido = nodo.get("content") or {}
            estado = (nodo.get("fieldValueByName") or {}).get("name")
            if (
                contenido.get("repository", {}).get("nameWithOwner") == repo
                and contenido.get("state") == "OPEN"
                and estado
            ):
                actuales = [e["name"] for e in contenido["labels"]["nodes"]]
                if etiqueta_de_estado(estado) not in actuales or any(
                    e.startswith("estado:") and e != etiqueta_de_estado(estado) for e in actuales
                ):
                    _api_poner_etiqueta(token, repo, contenido["number"], actuales, estado)
        if not datos["pageInfo"]["hasNextPage"]:
            return
        cursor = datos["pageInfo"]["endCursor"]


def main() -> int:
    token = os.environ.get("PROJECT_TOKEN")
    if not token:
        print("Falta el secreto PROJECT_TOKEN: no se sincroniza el tablero.")
        return 0
    repo = os.environ["GITHUB_REPOSITORY"]
    evento = os.environ.get("GITHUB_EVENT_NAME", "")
    if evento in ("schedule", "workflow_dispatch"):
        _api_espejo(token, repo)
        return 0
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as archivo:
        payload = json.load(archivo)
    for numero, estado in decidir(evento, payload):
        print(f"#{numero} -> {estado}")
        _api_mover(token, repo, numero, estado)
    return 0


if __name__ == "__main__":
    sys.exit(main())
