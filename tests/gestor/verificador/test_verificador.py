"""Verificador del gestor: errores sembrados y montos en letras (estilo de los escritos)."""

from datetime import date
from decimal import Decimal

from app.gestor.verificador.servicio import verificar_texto


def test_verificador_detecta_errores_sembrados(corpus):
    contexto = {
        "demandante": {
            "nombre": "María Gómez",
            "genero": "F",
            "documento": "cédula 52.123.456",
            "tratamiento": "señora",
        },
        "demandado": {"nombre": "Carlos Pérez", "genero": "M", "documento": "cédula 1.075.222"},
        "alimentarios": [],
        "abogado": {"documento": ""},
        "caso": {"radicado": "41001311000220250012300"},
        "m": {},
        "liquidacion": None,
    }
    texto = (
        "El señor María Gómez, identificada con C.C. 52.123.456, cobra a Carlos Pérez "
        "identificada con C.C. 99.999.999 la suma de DOS MIL PESOS M/CTE ($3.000,00). "
        "Radicado 41001-31-10-002-2025-00999-00. Hecho del 31 de febrero de 2025. "
        "Según el art. 9999 del Código Civil. Queda {{ pendiente }} y el/la demandante."
    )
    informe = verificar_texto(texto, contexto, corpus, date(2026, 11, 30))
    controles = {(h.nivel, h.control) for h in informe.hallazgos}
    for esperado in [
        ("bloqueante", "plantilla"),
        ("bloqueante", "letras"),
        ("bloqueante", "radicado"),
        ("bloqueante", "fechas"),
        ("bloqueante", "concordancia"),
        ("bloqueante", "citas"),
        ("advertencia", "cifras"),
        ("advertencia", "documentos"),
        ("advertencia", "concordancia"),
    ]:
        assert esperado in controles, esperado
    assert informe.estado == "bloqueado"


def test_monto_en_letras_correcto_no_se_marca(corpus):
    contexto = {
        "m": {},
        "liquidacion": None,
        "caso": {},
        "abogado": {},
        "montos_adicionales": {Decimal("1500000")},
    }
    informe = verificar_texto(
        "UN MILLÓN QUINIENTOS MIL PESOS M/CTE ($1.500.000,00).", contexto, corpus
    )
    assert informe.estado == "verificado"
