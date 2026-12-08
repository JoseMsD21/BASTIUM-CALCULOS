"""Reglas del flujo "Sincronizar tablero": qué columna toca cada evento de GitHub."""

import pytest

from scripts.sincronizar_tablero import (
    ARCHIVAR,
    OPCIONES,
    decidir,
    etiqueta_de_estado,
    issues_que_cierra,
)


def test_issues_que_cierra_reconoce_las_palabras_de_github_sin_repetir():
    texto = "Closes #79\nTambién fixes #80 y resolves #79. Ver #81 (solo mención)."
    assert issues_que_cierra(texto) == [79, 80]
    assert issues_que_cierra(None) == []


@pytest.mark.parametrize(
    ("accion", "estado_issue", "esperado"),
    [
        ("assigned", "open", [(5, "En progreso")]),
        ("assigned", "closed", []),
        ("closed", "closed", [(5, ARCHIVAR)]),
        ("reopened", "open", [(5, "Listo")]),
        ("edited", "open", []),
    ],
)
def test_eventos_de_issue(accion, estado_issue, esperado):
    payload = {"action": accion, "issue": {"number": 5, "state": estado_issue}}
    assert decidir("issues", payload) == esperado


@pytest.mark.parametrize(
    ("etiqueta", "esperado"),
    [
        ("bloqueado-abogado", [(5, "Bloqueado")]),
        ("decision-jose", [(5, "Bloqueado")]),
        ("dato-externo", [(5, "Bloqueado")]),
        ("estado:listo", [(5, "Listo")]),
        ("estado:backlog", [(5, "Backlog")]),
        ("bug", []),
    ],
)
def test_etiquetas_en_issue(etiqueta, esperado):
    payload = {
        "action": "labeled",
        "issue": {"number": 5, "state": "open"},
        "label": {"name": etiqueta},
    }
    assert decidir("issues", payload) == esperado


def _pr(accion, body="Closes #79", merged=False, etiqueta=None):
    payload = {"action": accion, "pull_request": {"body": body, "merged": merged}}
    if etiqueta:
        payload["label"] = {"name": etiqueta}
    return payload


def test_pr_abierto_pasa_sus_issues_a_en_revision():
    assert decidir("pull_request", _pr("opened")) == [(79, "En revisión")]


def test_pr_integrado_archiva_sus_issues_y_cerrado_sin_integrar_no_mueve():
    assert decidir("pull_request", _pr("closed", merged=True)) == [(79, ARCHIVAR)]
    assert decidir("pull_request", _pr("closed", merged=False)) == []


def test_pr_con_cambios_solicitados_vuelve_a_en_progreso_y_al_quitarla_a_revision():
    pedidos = _pr("labeled", etiqueta="cambios-solicitados")
    corregidos = _pr("unlabeled", etiqueta="cambios-solicitados")
    assert decidir("pull_request", pedidos) == [(79, "En progreso")]
    assert decidir("pull_request", corregidos) == [(79, "En revisión")]


def test_pr_escalado_al_responsable_queda_bloqueado():
    assert decidir("pull_request", _pr("labeled", etiqueta="decision-jose")) == [(79, "Bloqueado")]


def test_pr_sin_closes_no_mueve_nada():
    assert decidir("pull_request", _pr("opened", body="Solo documentación")) == []


def test_etiqueta_de_estado_y_archivada_sin_etiqueta():
    assert etiqueta_de_estado("En revisión") == "estado:en-revision"
    assert etiqueta_de_estado(ARCHIVAR) is None


def test_el_tablero_no_tiene_columna_hecho():
    assert "Hecho" not in OPCIONES
    assert set(OPCIONES) == {"Backlog", "Listo", "En progreso", "En revisión", "Bloqueado"}
