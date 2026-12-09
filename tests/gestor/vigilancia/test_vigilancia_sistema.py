"""Vigilancia (portal falso y carpeta), notificaciones, licencias, respaldo y sistema completo."""

import json
from datetime import date, datetime

import pytest

from app.gestor.nucleo.reloj import RelojFijo
from app.gestor.plataforma import licencias
from app.gestor.plataforma.llaves import AlmacenEnMemoria
from app.gestor.sistema import crear_sistema
from app.gestor.vigilancia.clasificador import clasificar, termino_literal
from app.gestor.vigilancia.enlace_web import ClienteWeb, RespuestaWeb
from app.gestor.vigilancia.notificador import Aviso
from app.gestor.vigilancia.rama_judicial import (
    URL_BASE,
    ClienteRamaJudicial,
    interpretar_actuaciones,
    interpretar_procesos,
)
from tests.gestor.ayudas import APODERADO

RADICADO = "41001311000220250012300"


class PortalFalso:
    """Simula la API del portal: cuenta las llamadas para probar el ahorro."""

    def __init__(self):
        self.ultima = "2026-11-20T00:00:00"
        self.actuaciones = [
            {
                "idRegActuacion": 1,
                "fechaActuacion": "2026-11-10T00:00:00",
                "actuacion": "Auto admite demanda",
                "anotacion": "Se admite la demanda verbal.",
            },
            {
                "idRegActuacion": 2,
                "fechaActuacion": "2026-11-20T00:00:00",
                "actuacion": "Fijación estado",
                "anotacion": "Estado No. 120",
            },
        ]
        self.llamadas = []

    def __call__(self, url, cab, cuerpo, espera, metodo):
        self.llamadas.append(url)
        if "NumeroRadicacion" in url:
            datos = {
                "procesos": [
                    {
                        "idProceso": 777,
                        "llaveProceso": RADICADO,
                        "despacho": "JUZGADO 002 DE FAMILIA DE NEIVA",
                        "fechaUltimaActuacion": self.ultima,
                    }
                ]
            }
        else:
            datos = {"actuaciones": self.actuaciones, "paginacion": {"cantidadPaginas": 1}}
        return 200, json.dumps(datos).encode()


@pytest.fixture
def sistema(tmp_path):
    s = crear_sistema(tmp_path / "datos", RelojFijo(datetime(2026, 11, 30, 9)), ":memory:")
    s.config.datos["despacho"].update(APODERADO)
    yield s
    s.cerrar()


@pytest.fixture
def caso_vigilado(sistema):
    cid = sistema.clientes.crear("Ana Gómez", "52111222", genero="F", autoriza_datos=True)
    caso = sistema.casos.abrir_caso(
        cid, "FAM_UNION_MARITAL", "Unión marital Ana", rol_cliente="demandado"
    )
    sistema.casos.vincular_radicado(caso, RADICADO)
    return caso


def test_clasificador_por_reglas_y_termino_literal():
    assert clasificar("Auto inadmite demanda").tipo == "INADMISION"
    assert clasificar("Auto que libra mandamiento de pago").tipo == "MANDAMIENTO_PAGO"
    assert clasificar("Auto fija fecha audiencia inicial").tipo == "AUDIENCIA"
    assert clasificar("Constancia secretarial").tipo == "OTRO"
    assert termino_literal("corre traslado por el término de tres (3) días") == 3
    assert termino_literal("en el término de cinco días hábiles") == 5


def test_interpretar_respuestas_del_portal_tolerante():
    p = interpretar_procesos(
        {
            "Procesos": [
                {
                    "IdProceso": 9,
                    "LlaveProceso": RADICADO,
                    "FechaUltimaActuacion": "2026-01-02T00:00:00",
                }
            ]
        }
    )
    assert p[0].id_proceso == "9" and p[0].fecha_ultima_actuacion == date(2026, 1, 2)
    a = interpretar_actuaciones(
        {
            "actuaciones": [
                {"fechaActuacion": "malo"},
                {"fechaActuacion": "2026-01-03", "actuacion": "X"},
            ]
        }
    )
    assert len(a) == 1


def test_primera_consulta_importa_historial_sin_alarmas(sistema, caso_vigilado):
    portal = PortalFalso()
    sistema.vigilancia.rama = ClienteRamaJudicial(portal, pausa=0)
    resumen = sistema.vigilancia.revisar_todo()
    assert resumen["errores"] == 0
    acts = sistema.casos.obtener(caso_vigilado)["actuaciones"]
    assert {a["estado"] for a in acts} == {"propuesta"} and len(acts) == 2
    titulos = [n["titulo"] for n in sistema.notificador.pendientes()]
    assert titulos == ["Historial del expediente importado"]


def test_sin_cambios_no_descarga_actuaciones(sistema, caso_vigilado):
    portal = PortalFalso()
    sistema.vigilancia.rama = ClienteRamaJudicial(portal, pausa=0)
    sistema.vigilancia.revisar_todo()
    antes = len(portal.llamadas)
    sistema.vigilancia.revisar_todo()
    assert len(portal.llamadas) - antes == 1  # solo la consulta de la fecha


def test_novedad_genera_termino_provisional_y_aviso_urgente(sistema, caso_vigilado):
    portal = PortalFalso()
    sistema.vigilancia.rama = ClienteRamaJudicial(portal, pausa=0)
    sistema.vigilancia.revisar_todo()
    portal.ultima = "2026-11-27T00:00:00"
    portal.actuaciones.append(
        {
            "idRegActuacion": 3,
            "fechaActuacion": "2026-11-27T00:00:00",
            "actuacion": "Auto admite demanda de reconvención",
            "anotacion": "Se admite y se corre traslado.",
        }
    )
    resumen = sistema.vigilancia.revisar_todo()
    assert resumen["novedades"] == 1
    terminos = [t for t in sistema.casos.terminos(caso_vigilado) if t["provisional"]]
    assert terminos and terminos[0]["descripcion"].startswith("Contestar la demanda")
    # Auto del viernes 27: estado el lunes 30; 20 días hábiles con el 8-dic festivo y la
    # vacancia del 20-dic al 10-ene, y el lunes 11-ene festivo de Reyes.
    assert terminos[0]["vencimiento"] == "2027-01-20"
    aviso = sistema.notificador.pendientes()[0]
    assert aviso["nivel"] == "urgente" and "provisional" in aviso["cuerpo"]
    act = next(
        a
        for a in sistema.casos.obtener(caso_vigilado)["actuaciones"]
        if "reconvención" in a["descripcion"]
    )
    sistema.casos.confirmar_actuacion(act["id"], date(2026, 12, 1))
    abiertos = [
        t
        for t in sistema.casos.terminos(caso_vigilado)
        if t["estado"] == "abierto" and t["actuacion_id"] == act["id"]
    ]
    assert abiertos and not any(t["provisional"] for t in abiertos)


def test_tres_fallos_seguidos_avisan_degradacion(sistema, caso_vigilado):
    def caido(url, cab, cuerpo, espera, metodo):
        return 503, b"fuera de servicio"

    sistema.vigilancia.rama = ClienteRamaJudicial(caido, pausa=0, dormir=lambda s: None)
    for _ in range(3):
        sistema.vigilancia.revisar_todo()
    assert any(n["titulo"] == "Vigilancia en pausa" for n in sistema.notificador.pendientes())
    # Cortacircuitos: la fuente caída queda en pausa y no se vuelve a golpear el portal.
    assert sistema.vigilancia.revisar_todo()["en_pausa"] == 1
    evento = sistema.ctx.conexion.execute(
        "SELECT tipo FROM calidad_eventos WHERE modulo = 'vigilancia'"
    ).fetchone()
    assert evento["tipo"] == "fuente_caida"


def test_carpeta_del_expediente_copia_y_avisa(sistema, caso_vigilado, tmp_path):
    expediente = tmp_path / "OneDrive" / "Expediente"
    expediente.mkdir(parents=True)
    (expediente / "01Demanda.txt").write_text("Demanda inicial", encoding="utf-8")
    sistema.casos.vincular_radicado(caso_vigilado, RADICADO, carpeta_expediente=str(expediente))
    sistema.ctx.conexion.execute(
        "UPDATE vigilancias SET activa = 0 WHERE fuente = 'rama_judicial'"
    )
    sistema.vigilancia.revisar_todo()  # primera vez: línea base, sin avisos
    (expediente / "05AutoRequiere.txt").write_text(
        "Auto que requiere a la parte demandada para que en el término de cinco (5) días "
        "aporte el inventario de bienes.",
        encoding="utf-8",
    )
    resumen = sistema.vigilancia.revisar_todo()
    assert resumen["novedades"] == 1
    codigo = sistema.casos.obtener(caso_vigilado)["caso"]["codigo"]
    copia = sistema.config.carpeta_casos / codigo / "expediente" / "05AutoRequiere.txt"
    assert copia.exists()
    act = sistema.casos.obtener(caso_vigilado)["actuaciones"][0]
    assert act["tipo"] == "REQUERIMIENTO" and act["origen"] == "carpeta"
    assert any(t["cantidad"] == 5 for t in sistema.casos.terminos(caso_vigilado))


def test_alerta_diaria_de_terminos_en_rojo_sin_repetir(sistema, caso_vigilado):
    sistema.casos.crear_termino(caso_vigilado, "Contestar", date(2026, 11, 27), 1, "dias")
    assert sistema.vigilancia.alertar_terminos() == 1
    assert sistema.vigilancia.alertar_terminos() == 0


def test_eventos_alerta_llegan_a_la_bandeja(sistema):
    sistema.clientes.crear("Sin Autorización", "999888")
    sistema.ctx.despachar()
    assert any("Autorización" in n["titulo"] for n in sistema.notificador.pendientes())


def test_licencias_validan_dependencias():
    assert licencias.validar(frozenset({"documentos"})) == [
        "«Automatizador de documentos» requiere «Gestor de casos»."
    ]
    assert licencias.validar(frozenset(licencias.MODULOS)) == []


def test_respaldo_cifrado_del_sistema_completo_se_restaura(sistema, caso_vigilado):
    sistema.respaldos.almacen = AlmacenEnMemoria()
    sistema.respaldos.configurar()
    sistema.respaldos.respaldar_ahora()
    prueba = sistema.respaldos.probar_restauracion()
    assert prueba["resultado"] == "correcta" and "1 casos" in prueba["detalle"]


def test_a_la_rama_judicial_solo_viaja_el_radicado():
    """Consulta pública autorizada por el despacho (Sprint 123, P6): GET, sin cuerpo ni datos
    del cliente, solo el radicado o el id del proceso, con pausa entre consultas."""
    enviados = []

    def transporte(url, cabeceras, cuerpo, espera, metodo):
        enviados.append((url, cuerpo, metodo, dict(cabeceras)))
        if "NumeroRadicacion" in url:
            return 200, json.dumps(
                {"procesos": [{"idProceso": 777, "llaveProceso": RADICADO}]}
            ).encode()
        return 200, json.dumps({"actuaciones": [], "paginacion": {"cantidadPaginas": 1}}).encode()

    pausas = []
    cliente = ClienteRamaJudicial(transporte, pausa=3, dormir=pausas.append)
    cliente.consultar(RADICADO)
    cliente.actuaciones("777")
    assert enviados
    for url, cuerpo, metodo, cabeceras in enviados:
        assert url.startswith(URL_BASE) and metodo == "GET" and cuerpo is None
        consulta = url.split("?", 1)[1] if "?" in url else ""
        assert RADICADO in url or "777" in url
        assert "Authorization" not in cabeceras and "Cookie" not in cabeceras
        assert "Ana" not in consulta and "52111222" not in consulta
    assert pausas  # la segunda consulta esperó


def test_al_enlace_del_juzgado_solo_se_pide_la_pagina_publica():
    pedidos = []

    def transporte(url, cabeceras, espera):
        pedidos.append((url, dict(cabeceras)))
        return RespuestaWeb(200, {}, b"<html><body>Estado 120</body></html>")

    ClienteWeb(transporte).obtener("https://juzgado.ramajudicial.gov.co/estados")
    ((url, cabeceras),) = pedidos
    assert url == "https://juzgado.ramajudicial.gov.co/estados"
    assert "Authorization" not in cabeceras and "Cookie" not in cabeceras


def test_los_avisos_solo_llegan_a_la_bandeja_interna(sistema, monkeypatch):
    """Aunque haya Telegram y SMTP configurados, nada sale del equipo (ADR-010, bloque P)."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token")
    monkeypatch.setenv("BASTIUM_SMTP_CLAVE", "clave")
    sistema.config.datos["notificaciones"] = {
        "telegram_chat_id": "123",
        "correo_smtp": "smtp.despacho.co:587",
        "correo_usuario": "a@despacho.co",
        "correo_destino": "b@despacho.co",
    }
    aviso_id = sistema.notificador.avisar(Aviso("urgente", "Término por vencer", "Detalle"))
    fila = sistema.ctx.conexion.execute(
        "SELECT canales_json FROM notificaciones WHERE id = ?", (aviso_id,)
    ).fetchone()
    assert json.loads(fila["canales_json"]) == ["bandeja"]
