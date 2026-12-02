"""Orquestador de IA (con proveedores falsos) y extracción con evidencia literal."""

import json

import pytest

from bastium.agentes.base import ErrorProveedor, Respuesta
from bastium.agentes.enrutador import Enrutador, Eslabon, SinIA, extraer_json, parsear_cadena
from bastium.agentes.http import pedir_json
from bastium.agentes.proveedores import (
    ProveedorAnthropic,
    ProveedorCompatibleOpenAI,
    ProveedorGemini,
)
from bastium.agentes.tareas import CLASIFICAR_ACTUACION, EXTRAER_DATOS
from bastium.extraccion import pre_extractor
from bastium.extraccion.extractor import Extractor

RELATO = (
    "Soy María Fernanda Gómez Ruiz, cédula 52.123.456. El papá de mi hija Sofía, Carlos Andrés "
    "Pérez con C.C. 1075222333, firmó un acta de conciliación el 10 de mayo de 2024 en la "
    "Comisaría Segunda de Neiva donde se comprometió a pagar $300.000 cada mes, los días 5. "
    "Desde el 5 de noviembre de 2025 no volvió a pagar. Mi celular es 300 123 4567."
)


class ProveedorFalso:
    def __init__(self, nombre, respuestas, es_local=False):
        self.nombre, self.es_local = nombre, es_local
        self.respuestas, self.recibidos = list(respuestas), []

    def generar(self, modelo, solicitud):
        self.recibidos.append(solicitud)
        r = self.respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return Respuesta(r, self.nombre, modelo, 100, 50)


def enrutador(ctx, proveedores, cadena=("falso:m1",), presupuesto=10_000):
    cadenas = {k: parsear_cadena(list(cadena)) for k in ("bajo", "medio", "alto", "verificador")}
    return Enrutador(ctx, {p.nombre: p for p in proveedores}, cadenas,
                     presupuesto_diario=presupuesto)


def test_parsear_cadena_con_modelo_que_tiene_dos_puntos():
    assert parsear_cadena(["ollama:qwen2.5:7b", "malo"]) == [Eslabon("ollama", "qwen2.5:7b")]


def test_extraer_json_tolera_bloques():
    assert extraer_json('Aquí va:\n```json\n{"a": 1}\n```') == {"a": 1}
    assert extraer_json('texto {"b": [1]} fin') == {"b": [1]}


def test_enrutador_seudonimiza_restaura_cachea_y_registra(ctx):
    falso = ProveedorFalso("falso", ['{"tipo": "OTRO", "resumen": "Auto de [PERSONA_1]"}'])
    e = enrutador(ctx, [falso])
    r1 = e.ejecutar(CLASIFICAR_ACTUACION, "Auto que requiere a Carlos Pérez", caso_id=1,
                    nombres=("Carlos Pérez",))
    assert "Carlos Pérez" not in falso.recibidos[0].usuario
    assert "Auto de Carlos Pérez" in r1.texto
    r2 = e.ejecutar(CLASIFICAR_ACTUACION, "Auto que requiere a Carlos Pérez", caso_id=1,
                    nombres=("Carlos Pérez",))
    assert r2.desde_cache and len(falso.recibidos) == 1
    assert e.consumo_hoy() == 150


def test_enrutador_pasa_al_siguiente_si_falla_y_local_no_seudonimiza(ctx):
    roto = ProveedorFalso("nube", [ErrorProveedor("429")])
    local = ProveedorFalso("local", ['{"ok": true}'], es_local=True)
    e = enrutador(ctx, [roto, local], ("nube:x", "local:y"))
    r = e.ejecutar(CLASIFICAR_ACTUACION, "Texto con Ana Ruiz", nombres=("Ana Ruiz",))
    assert r.proveedor == "local" and "Ana Ruiz" in local.recibidos[0].usuario


def test_presupuesto_agotado_solo_permite_locales(ctx):
    nube = ProveedorFalso("nube", ['{"a":1}', '{"a":1}'])
    e = enrutador(ctx, [nube], ("nube:x",), presupuesto=100)
    e.ejecutar(CLASIFICAR_ACTUACION, "uno")
    with pytest.raises(SinIA):
        e.ejecutar(CLASIFICAR_ACTUACION, "dos")


def test_verificador_excluye_al_redactor(ctx):
    a = ProveedorFalso("a", ["x"])
    b = ProveedorFalso("b", ['{"observaciones": []}'])
    e = enrutador(ctx, [a, b], ("a:m", "b:m"))
    r = e.ejecutar(CLASIFICAR_ACTUACION, "escrito", verificador=True, excluir_proveedor="a")
    assert r.proveedor == "b" and not a.recibidos


def test_proveedores_arman_peticiones_correctas():
    capturas = []

    def transporte(url, cab, cuerpo, espera, metodo):
        capturas.append((url, cab, json.loads(cuerpo)))
        if "googleapis" in url:
            datos = {"candidates": [{"content": {"parts": [{"text": "hola"}]}}],
                     "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 1}}
        elif "anthropic" in url:
            datos = {"content": [{"type": "text", "text": "hola"}],
                     "usage": {"input_tokens": 3, "output_tokens": 1}}
        else:
            datos = {"choices": [{"message": {"content": "hola"}}],
                     "usage": {"prompt_tokens": 3, "completion_tokens": 1}}
        return 200, json.dumps(datos).encode()

    from bastium.agentes.base import Solicitud
    s = Solicitud("sis", "usr", json=True)
    for p, modelo in [(ProveedorGemini("k", transporte), "gemini-2.5-flash"),
                      (ProveedorAnthropic("k", transporte), "claude-haiku-5-5"),
                      (ProveedorCompatibleOpenAI("qwen", "https://q/v1", "k",
                                                 transporte=transporte), "qwen-plus")]:
        r = p.generar(modelo, s)
        assert (r.texto, r.tokens_entrada, r.tokens_salida) == ("hola", 3, 1)
    assert capturas[0][1]["x-goog-api-key"] == "k"
    assert capturas[0][2]["generationConfig"]["responseMimeType"] == "application/json"
    assert capturas[1][1]["anthropic-version"] == "2023-06-01"
    assert capturas[2][0] == "https://q/v1/chat/completions"
    assert capturas[2][2]["response_format"] == {"type": "json_object"}


def test_pedir_json_reintenta_429_y_luego_falla():
    llamadas = []

    def transporte(url, cab, cuerpo, espera, metodo):
        llamadas.append(1)
        return 429, b"cuota"

    with pytest.raises(ErrorProveedor):
        pedir_json("https://x", {}, transporte=transporte, dormir=lambda s: None)
    assert len(llamadas) == 3


def test_pre_extractor_encuentra_datos_con_posicion():
    h = pre_extractor.extraer(RELATO)
    tipos = {(x.tipo, x.valor) for x in h}
    assert ("documento", "52123456") in tipos and ("documento", "1075222333") in tipos
    assert ("monto", "300000") in tipos
    assert ("fecha", "2024-05-10") in tipos and ("fecha", "2025-11-05") in tipos
    assert ("telefono", "3001234567") in tipos
    assert ("monto", "52123456") not in tipos  # una cédula no es un monto


def test_extractor_descarta_datos_sin_respaldo_literal(ctx, catalogo):
    proceso = catalogo.proceso("FAM_EJECUTIVO_ALIMENTOS")
    respuesta_ia = {
        "campos": {
            "cuota_mensual": {"valor": "300000", "evidencia": "pagar $300.000 cada mes"},
            "fecha_titulo": {"valor": "2024-05-10", "evidencia": "el 10 de mayo de 2024"},
            "dia_pago": {"valor": "5", "evidencia": "los días 5"},
            "autoridad_titulo": {"valor": "Juzgado 1", "evidencia": "inventado por el modelo"},
            "cuotas_adeudadas_desde": {"valor": "2025-12-05", "evidencia": "no volvió a pagar"},
        },
        "partes": [{"rol": "demandado", "nombre": "Carlos Andrés Pérez",
                    "documento": "1075222333", "genero": "M", "evidencia": "Carlos Andrés"},
                   {"rol": "alimentario", "nombre": "Valentina", "genero": "F", "evidencia": ""}],
        "hechos": [{"texto": "Carlos se obligó a pagar $300.000 mensuales.",
                    "fecha": "2024-05-10", "evidencia": "se comprometió a pagar $300.000"}],
    }
    falso = ProveedorFalso("falso", [json.dumps(respuesta_ia)])
    propuesta = Extractor(enrutador(ctx, [falso])).proponer(
        RELATO, proceso, catalogo.campos_comunes, nombres_conocidos=("María Fernanda Gómez Ruiz",))
    claves = {d.clave: d.valor for d in propuesta.campos}
    # La fecha inventada por la IA se descarta y la determinista (con frase literal) la reemplaza.
    assert claves == {"cuota_mensual": "300000", "fecha_titulo": "2024-05-10", "dia_pago": "5",
                      "cuotas_adeudadas_desde": "2025-11-05"}
    origen = {d.clave: d.origen for d in propuesta.campos}
    assert origen["cuotas_adeudadas_desde"] == "determinista" and origen["dia_pago"] == "ia"
    assert any("sin respaldo" in d for d in propuesta.descartados)
    assert any("fecha no aparece" in d for d in propuesta.descartados)  # 2025-12-05 inventada
    assert [p.nombre for p in propuesta.partes] == ["Carlos Andrés Pérez"]
    assert propuesta.hechos[0][1] is not None
    assert "52.123.456" not in falso.recibidos[0].usuario  # documento seudonimizado
    assert EXTRAER_DATOS.nombre == "extraer_datos"


def test_extractor_sin_ia_devuelve_lo_determinista(catalogo):
    texto = RELATO + " Radicado 41001-31-10-002-2025-00123-00."
    p = Extractor(None).proponer(texto, catalogo.proceso("FAM_EJECUTIVO_ALIMENTOS"))
    assert p.radicado == "41001311000220250012300" and p.uso_ia is None
    # Sin IA: cada dato con su frase literal y solo si la frase no es ambigua.
    assert {d.clave: d.valor for d in p.campos} == {
        "fecha_titulo": "2024-05-10", "cuota_mensual": "300000",
        "cuotas_adeudadas_desde": "2025-11-05", "dia_pago": "5"}
    assert all(d.origen == "determinista" and d.evidencia in texto for d in p.campos)
    # Hechos en orden cronológico; la identificación y el celular no son hechos.
    assert [h[1].isoformat() for h in p.hechos if h[1]] == ["2024-05-10", "2025-11-05"]
    assert not any("celular" in h[0] or h[0].startswith("Soy") for h in p.hechos)


def test_sugerir_proceso_y_frases_respetan_abreviaturas(catalogo):
    from bastium.extraccion import heuristica
    assert heuristica.sugerir_proceso(RELATO, catalogo)[0][0] == "FAM_EJECUTIVO_ALIMENTOS"
    assert heuristica.sugerir_proceso("La EPS me negó la cirugía", catalogo)[0][0] == \
        "CONST_TUTELA"
    partes = [f for f, _ in heuristica.frases("Habló con el Dr. Ruiz. Firmó con C.C. 123. Fin.")]
    assert partes == ["Habló con el Dr. Ruiz.", "Firmó con C.C. 123.", "Fin."]
