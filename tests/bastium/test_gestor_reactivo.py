"""Gestor de casos reactivo: anexos por fecha, abonos, cálculo automático y diagnóstico."""

from datetime import date
from decimal import Decimal

import pytest

from bastium.casos.anexos import ServicioAnexos, sugerir
from bastium.casos.auto_calculo import CalculoAutomatico
from bastium.flujo.diagnostico import ServicioDiagnostico
from bastium.nucleo.errores import DatoInvalido


def _completar_alimentos(casos, caso_id, reajuste="Ninguno"):
    casos.agregar_parte(caso_id, "demandado", "Carlos Andrés Pérez", genero="M",
                        documento_numero="1075222333", direccion="Calle 5 # 10-20, Neiva")
    casos.agregar_parte(caso_id, "alimentario", "Sofía Pérez Gómez", genero="F",
                        fecha_nacimiento="12/03/2015")
    return casos.aplicar_datos(caso_id, {
        "ciudad_juzgado": "Neiva", "titulo_ejecutivo": "acta de conciliación",
        "fecha_titulo": "10 de mayo de 2024", "autoridad_titulo": "Comisaría Segunda de Neiva",
        "cuota_mensual": "$ 300.000", "dia_pago": "5", "tipo_reajuste": reajuste,
        "cuotas_adeudadas_desde": "05/11/2025"})


@pytest.fixture
def auto(casos, ctx):
    calculo = CalculoAutomatico(casos)
    calculo.conectar()
    return calculo


def test_motor_se_activa_solo_cuando_estan_los_datos(casos, caso_alimentos, ctx, auto):
    casos.aplicar_datos(caso_alimentos, {"cuota_mensual": "300000"})
    ctx.despachar()
    assert casos.ultima_liquidacion(caso_alimentos) is None
    assert set(auto.faltantes_para_liquidar(caso_alimentos)) == {
        "fecha_titulo", "dia_pago", "cuotas_adeudadas_desde"}
    assert _completar_alimentos(casos, caso_alimentos) == {}
    ctx.despachar()
    liq = casos.ultima_liquidacion(caso_alimentos)
    assert liq is not None and Decimal(liq["resultado"]["saldo_total"]) > Decimal("3900000")
    # Idempotente: otro evento sin cambios no crea otra liquidación.
    casos.aplicar_datos(caso_alimentos, {"ciudad_juzgado": "Neiva"})
    ctx.despachar()
    total = ctx.conexion.execute("SELECT COUNT(*) FROM liquidaciones").fetchone()[0]
    assert total == 1
    aviso = ctx.conexion.execute(
        "SELECT datos_json FROM bandeja_salida WHERE tipo = 'caso.liquidado'").fetchone()
    assert aviso is not None


def test_abono_recalcula_y_baja_el_saldo(casos, caso_alimentos, ctx, auto):
    _completar_alimentos(casos, caso_alimentos)
    ctx.despachar()
    antes = Decimal(casos.ultima_liquidacion(caso_alimentos)["resultado"]["saldo_total"])
    casos.registrar_abono(caso_alimentos, "15/12/2025", "100.000", "Consignación")
    ctx.despachar()
    despues = Decimal(casos.ultima_liquidacion(caso_alimentos)["resultado"]["saldo_total"])
    assert despues < antes
    with pytest.raises(DatoInvalido, match="futura"):
        casos.registrar_abono(caso_alimentos, "2027-01-01", "1000")
    with pytest.raises(DatoInvalido, match="mayor que cero"):
        casos.registrar_abono(caso_alimentos, "2026-01-01", "0")


def test_reajuste_sin_series_avisa_en_vez_de_inventar(casos, caso_alimentos, auto):
    _completar_alimentos(casos, caso_alimentos, reajuste="SMMLV")
    resultado = auto.ejecutar(caso_alimentos)
    # Con las series del escritorio instaladas liquida; sin ellas avisa. Nunca ambas, nunca
    # ninguna: el gestor jamás adivina un SMMLV.
    assert (resultado.liquidacion_id is None) == bool(resultado.aviso)


def test_regimen_de_escritorio_deja_entrada_preparada_una_vez(casos, clientes, ctx, auto):
    cliente = clientes.crear("Ana Prueba", "1000", autoriza_datos=True)
    caso = casos.abrir_caso(cliente, "COM_EJECUTIVO_TITULO_VALOR", "Pagaré")
    casos.aplicar_datos(caso, {"capital": "5.000.000", "fecha_vencimiento": "2025-01-10"})
    primero = auto.ejecutar(caso)
    segundo = auto.ejecutar(caso)
    assert "escritorio" in primero.aviso and segundo.aviso
    marcas = ctx.conexion.execute(
        "SELECT COUNT(*) FROM bitacora WHERE accion = 'CALCULO_ESCRITORIO'").fetchone()[0]
    assert marcas == 1
    assert casos.ultima_liquidacion(caso) is None


def test_plazos_sustantivos_no_se_recrean_sin_cambio(casos, clientes, ctx, auto):
    cliente = clientes.crear("Luis Prueba", "2000", autoriza_datos=True)
    caso = casos.abrir_caso(cliente, "CONST_DERECHO_PETICION", "Petición")
    casos.aplicar_datos(caso, {"fecha_radicacion": "2026-11-02"})
    ctx.despachar()
    casos.aplicar_datos(caso, {"ciudad_juzgado": "Neiva"})
    ctx.despachar()
    filas = ctx.conexion.execute("SELECT estado FROM terminos WHERE caso_id = ?",
                                 (caso,)).fetchall()
    assert [f["estado"] for f in filas] == ["abierto"]


def test_anexos_se_numeran_por_fecha_y_sugieren_categoria(casos, caso_alimentos, ctx, tmp_path):
    anexos = ServicioAnexos(ctx, casos)
    recibo = tmp_path / "recibo.txt"
    recibo.write_text("Recibo de consignación por $150.000 del 20/12/2025.", encoding="utf-8")
    acta = tmp_path / "acta.txt"
    acta.write_text("Acta de conciliación del 10 de mayo de 2024. Cuota $300.000.",
                    encoding="utf-8")
    foto = tmp_path / "foto.png"
    foto.write_bytes(b"\x89PNG\r\n\x1a\nimagen")
    r1 = anexos.subir(caso_alimentos, recibo, "recibo.txt")
    r2 = anexos.subir(caso_alimentos, acta, "acta.txt")
    r3 = anexos.subir(caso_alimentos, foto, "2026-01-15_foto.png")
    assert r1["categoria"] == "recibo_abono" and r1["abono_sugerido"] == "150000"
    assert r2["categoria"] == "titulo_ejecutivo"
    assert r3["fecha_documento"] == "2026-01-15"
    orden = [(a["orden"], a["fecha_documento"]) for a in anexos.listar(caso_alimentos)]
    assert orden == [(1, "2024-05-10"), (2, "2025-12-20"), (3, "2026-01-15")]
    assert anexos.subir(caso_alimentos, acta, "copia.txt")["repetido"] is True
    anexos.actualizar(r3["id"], fecha_documento="01/01/2024")
    assert anexos.listar(caso_alimentos)[0]["id"] == r3["id"]
    with pytest.raises(DatoInvalido, match="Formato"):
        anexos.subir(caso_alimentos, acta, "virus.exe")
    linea = anexos.linea_de_tiempo(caso_alimentos)
    assert [e["fecha"] for e in linea if e["fecha"]] == sorted(
        e["fecha"] for e in linea if e["fecha"])


def test_sugerir_reconoce_registro_civil_y_poder():
    assert sugerir("registro.pdf", "REGISTRO CIVIL DE NACIMIENTO").categoria == "registro_civil"
    assert sugerir("x.docx", "Confiero poder especial amplio").categoria == "poder"
    assert sugerir("2025_03_04_otro.txt", "").fecha == date(2025, 3, 4)


def test_enlace_sin_radicado_activa_vigilancia_web(casos, caso_alimentos, ctx):
    casos.vincular_enlace(caso_alimentos, "https://www.ramajudicial.gov.co/web/x/expediente")
    fila = ctx.conexion.execute("SELECT fuente FROM vigilancias WHERE caso_id = ?",
                                (caso_alimentos,)).fetchone()
    assert fila["fuente"] == "enlace_web"
    with pytest.raises(DatoInvalido, match="https"):
        casos.vincular_enlace(caso_alimentos, "http://inseguro.co/expediente")


def test_diagnostico_guia_el_siguiente_paso(casos, caso_alimentos, ctx, auto):
    diagnostico = ServicioDiagnostico(casos, None, auto)
    d = diagnostico.diagnosticar(caso_alimentos)
    assert d.etapa == "preparacion" and d.etapas[0]["estado"] == "actual"
    assert d.siguiente_paso.startswith("Complete el dato")
    _completar_alimentos(casos, caso_alimentos)
    ctx.despachar()
    d = diagnostico.diagnosticar(caso_alimentos)
    assert d.completitud == 100 and not d.faltan_para_liquidar
    assert [doc.clave for doc in d.documentos] == ["poder_especial",
                                                   "demanda_ejecutiva_alimentos"]
    assert "formato" in d.siguiente_paso


def test_etapa_sugerida_por_actuacion_confirmada(casos, caso_alimentos):
    actuacion, _ = casos.registrar_actuacion(caso_alimentos, date(2026, 11, 20),
                                             "MANDAMIENTO_PAGO", "Libra mandamiento de pago",
                                             origen="rama_judicial")
    assert casos.etapa_sugerida(caso_alimentos) is None  # propuesta: no cuenta aún
    casos.confirmar_actuacion(actuacion, date(2026, 11, 23))
    assert casos.etapa_sugerida(caso_alimentos) == "mandamiento"
