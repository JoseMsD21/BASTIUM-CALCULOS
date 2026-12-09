"""Gestor de casos y de clientes: datos, faltantes, términos, liquidación, seguimiento."""

from contextlib import closing
from datetime import date, datetime
from decimal import Decimal

import pytest

from app.gestor.motor import Abono, ParametrosManuales
from app.gestor.nucleo.errores import DatoInvalido, ReglaIncumplida
from app.gestor.plataforma.bd import MIGRACIONES, conectar, migrar
from app.gestor.plataforma.bitacora import verificar_cadena


def test_migracion_idempotente_y_bitacora_inmodificable():
    with closing(conectar(":memory:")) as c:
        assert migrar(c) == len(MIGRACIONES)
        assert migrar(c) == len(MIGRACIONES)
        c.execute(
            "INSERT INTO bitacora (fecha, accion, entidad, datos_json, huella_anterior, huella)"
            " VALUES ('x','a','b','{}','0','1')"
        )
        with pytest.raises(Exception, match="inmodificable"):
            c.execute("UPDATE bitacora SET accion = 'z'")
        with pytest.raises(Exception, match="inmodificable"):
            c.execute("DELETE FROM bitacora")


def test_catalogo_completo_y_coherente(catalogo):
    assert {"FAMILIA", "CIVIL", "LABORAL", "CONSTITUCIONAL", "ADMINISTRATIVO"} <= set(
        catalogo.areas
    )
    familia = [p.codigo for p in catalogo.por_area()["FAMILIA"]]
    for codigo in (
        "FAM_EJECUTIVO_ALIMENTOS",
        "FAM_FIJACION_ALIMENTOS",
        "FAM_CUSTODIA",
        "FAM_UNION_MARITAL",
        "FAM_ADOPCION",
        "FAM_DIVORCIO",
    ):
        assert codigo in familia


def test_abrir_caso_crea_codigo_y_parte_cliente(casos, caso_alimentos):
    caso = casos.obtener(caso_alimentos)
    assert caso["caso"]["codigo"] == "BAS-2026-0001"
    assert caso["partes"][0]["rol"] == "demandante"
    assert caso["partes"][0]["documento_numero"] == "52123456"


def test_faltantes_guian_el_expediente_y_se_completan(casos, caso_alimentos):
    estado = casos.completitud(caso_alimentos)
    claves = [p.clave for p in estado.preguntas]
    assert "parte:demandado" in claves and "cuota_mensual" in claves
    assert not estado.completo
    casos.agregar_parte(
        caso_alimentos,
        "demandado",
        "Carlos Andrés Pérez",
        genero="M",
        documento_numero="1075222333",
        direccion="Calle 5 # 10-20, Neiva",
    )
    casos.agregar_parte(
        caso_alimentos,
        "alimentario",
        "Sofía Pérez Gómez",
        genero="F",
        fecha_nacimiento="12/03/2015",
    )
    errores = casos.aplicar_datos(
        caso_alimentos,
        {
            "ciudad_juzgado": "Neiva",
            "titulo_ejecutivo": "acta de conciliación",
            "fecha_titulo": "10 de mayo de 2024",
            "autoridad_titulo": "Comisaría Segunda de Neiva",
            "cuota_mensual": "$ 300.000",
            "dia_pago": "5",
            "tipo_reajuste": "smmlv",
            "cuotas_adeudadas_desde": "05/11/2025",
        },
    )
    assert errores == {}
    datos = casos.datos(caso_alimentos)
    assert datos["cuota_mensual"] == "300000" and datos["tipo_reajuste"] == "SMMLV"
    assert datos["fecha_titulo"] == "2024-05-10"
    assert casos.completitud(caso_alimentos).completo


def test_aplicar_datos_reporta_errores_por_campo(casos, caso_alimentos):
    errores = casos.aplicar_datos(
        caso_alimentos, {"cuota_mensual": "300.5", "dia_pago": "40", "inventado": "x"}
    )
    assert set(errores) == {"cuota_mensual", "dia_pago", "inventado"}


def test_liquidar_alimentos_con_reajuste_y_abono(casos, caso_alimentos):
    casos.aplicar_datos(
        caso_alimentos,
        {
            "fecha_titulo": "2024-05-10",
            "cuota_mensual": "300000",
            "dia_pago": "5",
            "tipo_reajuste": "SMMLV",
            "cuotas_adeudadas_desde": "2025-11-05",
        },
    )
    params = ParametrosManuales(
        {2024: Decimal("1300000"), 2025: Decimal("1423500"), 2026: Decimal("1750905")},
        fuente="Decretos anuales",
    )
    liq_id = casos.liquidar(
        caso_alimentos, date(2026, 2, 28), [Abono(date(2026, 1, 20), Decimal("100000"))], params
    )
    r = casos.liquidacion(liq_id)["resultado"]
    capital = Decimal(r["total_capital"])
    assert capital == Decimal("328500") * 2 + Decimal("404055") * 2
    assert r["huella"] and len(r["filas"]) >= 5
    assert any("pendientes" in a for a in r["alertas"])  # faltan partes del caso


def test_liquidar_bloquea_regimen_no_disponible(casos, clientes):
    cliente = clientes.crear(
        "Empresa SAS",
        "900123456",
        documento_tipo="NIT",
        tipo_persona="juridica",
        autoriza_datos=True,
    )
    caso = casos.abrir_caso(cliente, "COM_EJECUTIVO_TITULO_VALOR", "Pagaré")
    with pytest.raises(ReglaIncumplida, match="escritorio"):
        casos.liquidar(caso, date(2026, 11, 30))


def test_plazos_sustantivos_y_semaforo(casos, clientes, ctx):
    cliente = clientes.crear("Ana Torres", "36111222", genero="F", autoriza_datos=True)
    caso = casos.abrir_caso(cliente, "CONST_DERECHO_PETICION", "Petición a EPS")
    casos.aplicar_datos(
        caso, {"objeto_peticion": "Copia de historia clínica", "fecha_radicacion": "2026-11-20"}
    )
    [tid] = casos.calcular_plazos_sustantivos(caso)
    t = next(x for x in casos.terminos(caso) if x["id"] == tid)
    assert t["vencimiento"] == "2026-12-14"  # 15 días hábiles administrativos
    assert t["semaforo"] in ("verde", "amarillo", "rojo")
    assert casos.calcular_plazos_sustantivos(caso)  # idempotente: anula y recrea
    abiertos = [x for x in casos.terminos(caso) if x["estado"] == "abierto"]
    assert len(abiertos) == 1


def test_actuacion_propuesta_confirmacion_crea_terminos(casos, clientes):
    cliente = clientes.crear("Luis Rojas", "7711223", genero="M", autoriza_datos=True)
    caso = casos.abrir_caso(
        cliente, "CIV_EJECUTIVO_SINGULAR", "Cobro a Luis", rol_cliente="demandado"
    )
    act, nueva = casos.registrar_actuacion(
        caso,
        date(2026, 11, 23),
        "MANDAMIENTO_PAGO",
        "Auto libra mandamiento de pago",
        origen="rama_judicial",
        id_externo="99",
    )
    assert nueva
    assert casos.registrar_actuacion(
        caso,
        date(2026, 11, 23),
        "MANDAMIENTO_PAGO",
        "Auto libra mandamiento de pago",
        origen="rama_judicial",
        id_externo="99",
    ) == (act, False)
    creados = casos.confirmar_actuacion(act, date(2026, 11, 25))
    vencimientos = sorted(t["vencimiento"] for t in casos.terminos(caso) if t["id"] in creados)
    assert vencimientos == ["2026-12-02", "2026-12-10"]  # 5 y 10 hábiles (8-dic festivo)
    with pytest.raises(DatoInvalido):
        casos.confirmar_actuacion(act, date(2026, 11, 1))


def test_radicado_valida_y_activa_vigilancia(casos, caso_alimentos, ctx):
    assert casos.vincular_radicado(caso_alimentos, "41001-31-10-002-2025-00123-00") == (
        "41001-31-10-002-2025-00123-00"
    )
    fila = ctx.conexion.execute("SELECT * FROM vigilancias").fetchone()
    assert fila["parametro"] == "41001311000220250012300"
    with pytest.raises(DatoInvalido):
        casos.vincular_radicado(caso_alimentos, "123")


def test_conflicto_de_interes_avisa_sin_bloquear(casos, clientes, caso_alimentos, ctx):
    clientes.crear("Carlos Andrés Pérez", "1075222333", genero="M", autoriza_datos=True)
    casos.agregar_parte(
        caso_alimentos, "demandado", "Carlos Andrés Pérez", documento_numero="1075222333"
    )
    avisos = ctx.conexion.execute(
        "SELECT datos_json FROM bandeja_salida WHERE tipo = 'alerta'"
    ).fetchall()
    assert any("conflicto" in a["datos_json"].lower() for a in avisos)


def test_seguimiento_semanal_y_mensaje_de_estado(clientes, casos, caso_alimentos, ctx):
    cliente_id = casos.obtener(caso_alimentos)["cliente"]["id"]
    [estado] = clientes.seguimiento()
    assert estado.nivel == "sin_contacto"
    clientes.registrar_contacto(
        cliente_id,
        "whatsapp",
        "Se explicó la demanda",
        caso_id=caso_alimentos,
        fecha_hora=datetime(2026, 11, 21, 10, 0),
        compromisos=[("Enviar registro civil de Sofía", "cliente", date(2026, 12, 4))],
    )
    [estado] = clientes.seguimiento()
    assert estado.dias_sin_contacto == 9 and estado.nivel == "rojo"
    mensaje = clientes.mensaje_estado(caso_alimentos)
    assert mensaje.startswith("Estimada María:")
    assert "Enviar registro civil de Sofía" in mensaje and "4 de diciembre de 2026" in mensaje


def test_bitacora_encadenada_integra(casos, caso_alimentos, ctx):
    casos.obtener(caso_alimentos)
    assert verificar_cadena(ctx.conexion) is None
