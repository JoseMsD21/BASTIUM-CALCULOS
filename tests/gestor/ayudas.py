"""Ayudantes compartidos por las pruebas del gestor."""

from app.gestor.agentes.base import Respuesta
from app.gestor.agentes.enrutador import Enrutador, parsear_cadena

APODERADO = {
    "abogado": "Sebastián Prueba",
    "abogado_documento": "1.075.000.111",
    "tarjeta_profesional": "123.456",
    "correo": "litigio@bastium.co",
    "abogado_genero": "M",
}

CODIGO_CIVIL = """ARTÍCULO 1617. INDEMNIZACIÓN POR MORA EN OBLIGACIONES DE DINERO. Si la
obligación es de pagar una cantidad de dinero, la indemnización de perjuicios por la mora
está sujeta a las reglas siguientes: el interés legal se fija en seis por ciento anual.
ARTÍCULO 1653. IMPUTACIÓN DEL PAGO A INTERESES. Si se deben capital e intereses, el pago se
imputará primeramente a los intereses, salvo que el acreedor consienta expresamente.
"""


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
    return Enrutador(
        ctx, {p.nombre: p for p in proveedores}, cadenas, presupuesto_diario=presupuesto
    )
