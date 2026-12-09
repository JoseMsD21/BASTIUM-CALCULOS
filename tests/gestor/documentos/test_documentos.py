"""Documentos del gestor: plantillas base, render y la demanda de alimentos verificada."""

import zipfile

import pytest

from app.gestor.documentos.plantillas_base import PLANTILLAS, construir_plantillas
from app.gestor.documentos.render import renderizar, texto_docx
from app.gestor.documentos.servicio import ServicioDocumentos
from app.gestor.nucleo.errores import DatoInvalido, ReglaIncumplida


def test_plantillas_base_validas_y_reproducibles(tmp_path):
    hechas = construir_plantillas(tmp_path)
    assert len(hechas) == len(PLANTILLAS)
    for ruta in hechas:
        with zipfile.ZipFile(ruta) as zf:
            assert "word/document.xml" in zf.namelist()
    otra = construir_plantillas(tmp_path / "b")
    assert hechas[0].read_bytes() == otra[0].read_bytes()


def test_render_reporta_dato_faltante(tmp_path):
    [ruta] = [p for p in construir_plantillas(tmp_path) if p.stem == "memorial_impulso"]
    with pytest.raises(DatoInvalido, match="Falta un dato"):
        renderizar(ruta, {"caso": {}}, tmp_path / "salida.docx")


def test_demanda_ejecutiva_alimentos_completa_y_verificada(ctx, casos, caso_completo, corpus):
    docs = ServicioDocumentos(ctx, casos, corpus)
    resultado = docs.generar(caso_completo, "demanda_ejecutiva_alimentos")
    texto = texto_docx(resultado["ruta"])
    assert "JUEZ DE FAMILIA DE NEIVA (REPARTO)" in texto
    assert (
        "la señora María Fernanda Gómez Ruiz, mayor de edad, identificada con cédula de "
        "ciudadanía 52.123.456" in texto
    )
    assert (
        "el señor Carlos Andrés Pérez, identificado con cédula de ciudadanía "
        "1.075.222.333" in texto
    )
    assert "la niña Sofía Pérez Gómez (11 años)" in texto
    assert "UN MILLÓN OCHOCIENTOS MIL PESOS M/CTE ($1.800.000,00)" in texto  # 6 cuotas
    assert "1. El 10 de mayo de 2024 las partes conciliaron" in texto
    assert "{{" not in texto and "{%" not in texto
    bloqueantes = [h for h in resultado["informe"]["hallazgos"] if h["nivel"] == "bloqueante"]
    assert bloqueantes == []
    assert resultado["estado"] in ("verificado", "con_observaciones")
    assert docs.generar(caso_completo, "demanda_ejecutiva_alimentos")["version"] == 2


def test_documento_con_liquidacion_exige_liquidar(ctx, casos, clientes):
    cliente = clientes.crear("Pedro Gil", "123456", genero="M", autoriza_datos=True)
    caso = casos.abrir_caso(cliente, "CIV_EJECUTIVO_SINGULAR", "Cobro")
    with pytest.raises(ReglaIncumplida, match="liquide"):
        ServicioDocumentos(ctx, casos).generar(caso, "liquidacion_credito")
