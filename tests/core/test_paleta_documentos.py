"""Paleta decidida por el despacho el 27/11/2026 (Sprint 124 P1, Sprint 131 bloque L)."""

import re
from pathlib import Path

from app.core import paleta_documentos as paleta
from app.core import theme_colors as tema_claro

_TEMAS = Path(__file__).resolve().parents[2] / "app" / "assets" / "temas"
_ARCHIVOS_QSS = sorted(_TEMAS.glob("*.qss"))


def test_la_paleta_de_documentos_es_la_decidida_por_el_despacho():
    assert paleta.TINTA == "#18181B"
    assert paleta.HUESO == "#FAF9F6"
    assert paleta.BORGONA == "#AE1C21"
    assert paleta.LADRILLO == "#C82E2E"


def test_el_tema_claro_usa_la_tinta_y_el_hueso():
    assert tema_claro.TEXTO_PRIMARIO == paleta.TINTA
    assert tema_claro.FONDO == paleta.HUESO
    assert tema_claro.PRIMARIO == paleta.BORGONA


def test_el_qss_claro_usa_los_mismos_valores_que_theme_colors():
    contenido = (_TEMAS / "theme.qss").read_text(encoding="utf-8").upper()
    assert paleta.HUESO in contenido
    assert paleta.TINTA in contenido
    for viejo in ("#FAF8F4", "#2B2320"):
        assert viejo not in contenido


def _declaraciones_con_ladrillo(contenido: str):
    """Cada bloque `selector { ... }` que contiene el ladrillo, con sus propiedades."""
    sin_comentarios = re.sub(r"/\*.*?\*/", "", contenido, flags=re.DOTALL)
    for selector, cuerpo in re.findall(r"([^{}]+)\{([^{}]*)\}", sin_comentarios):
        if paleta.LADRILLO.lower() in cuerpo.lower():
            propiedades = dict(
                (nombre.strip().lower(), valor.strip().lower())
                for nombre, _, valor in (p.partition(":") for p in cuerpo.split(";"))
                if nombre.strip()
            )
            yield selector.strip(), propiedades


def _tamano_en_puntos(propiedades: dict[str, str]) -> float:
    valor = propiedades.get("font-size", "")
    numero = re.match(r"([\d.]+)\s*pt", valor)
    return float(numero.group(1)) if numero else 0.0


def test_el_ladrillo_no_se_usa_en_texto_de_menos_de_18_pt_en_ningun_qss():
    assert _ARCHIVOS_QSS, "no se encontraron temas .qss"
    for archivo in _ARCHIVOS_QSS:
        for selector, propiedades in _declaraciones_con_ladrillo(
            archivo.read_text(encoding="utf-8")
        ):
            for nombre in ("color", "selection-color"):
                if paleta.LADRILLO.lower() in propiedades.get(nombre, ""):
                    assert _tamano_en_puntos(propiedades) >= 18, (
                        f"{archivo.name}: {selector!r} pone texto pequeño en ladrillo"
                    )


def test_la_prueba_del_ladrillo_detecta_texto_pequeno():
    malo = "QLabel { color: #C82E2E; font-size: 10pt; }"
    ((selector, propiedades),) = list(_declaraciones_con_ladrillo(malo))
    assert selector == "QLabel"
    assert _tamano_en_puntos(propiedades) < 18
