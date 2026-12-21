"""Sprint 107: vista de sensibilidad "Ver con/sin indexación" (respuesta del
despacho, implementacion hibrida). Recalcula en memoria, sin tocar la base de
datos: ni las obligaciones guardadas ni el AuditLog de la liquidacion oficial."""

from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest

import database.session as session_module
from app.engine.indexation.historical_index import _IPC_INDICE_ACUMULADO
from app.engine.liquidation.politica import BANNER_VISTAS_NO_SUMABLES
from app.services.vista_sensibilidad_indexacion import (
    ObligacionVistaSensibilidad,
    liquidar_vista_sensibilidad,
)
from database.models import (
    AreaDerecho,
    AuditLog,
    Expediente,
    Obligacion,
    ParametroLegal,
    TipoObligacion,
)

FECHA_CORTE = date(2025, 12, 31)


def _expediente_civil(aplica_indexacion_ipc: bool, interes_sobre_capital_indexado: bool) -> int:
    session = session_module.get_session()
    for anio, valor in _IPC_INDICE_ACUMULADO.items():
        session.add(
            ParametroLegal(
                clave="IPC_INDICE_ACUMULADO",
                valor=valor,
                vigente_desde=date(anio, 1, 1),
                vigente_hasta=None,
                usuario="test",
                motivo=None,
                creado_en=datetime.now(),
            )
        )
    expediente = Expediente(
        radicado="2026-107",
        demandante="Ana",
        demandado="Luis",
        area_derecho=AreaDerecho.CIVIL_FAMILIA,
        fecha_corte_default=FECHA_CORTE,
    )
    session.add(expediente)
    session.flush()
    session.add(
        Obligacion(
            expediente_id=expediente.id,
            tipo=TipoObligacion.PUNTUAL,
            concepto="Dano emergente",
            categoria="DANO_EMERGENTE",
            fecha_origen=date(2024, 7, 1),
            valor=Decimal("1000000.00"),
            tasa_efectiva_anual=Decimal("6.00"),
            aplica_indexacion_ipc=aplica_indexacion_ipc,
            interes_sobre_capital_indexado=interes_sobre_capital_indexado,
        )
    )
    session.commit()
    expediente_id = expediente.id
    session.close()
    return expediente_id


def _banderas_guardadas(expediente_id: int) -> tuple[bool, bool]:
    session = session_module.get_session()
    obligacion = session.query(Obligacion).filter_by(expediente_id=expediente_id).one()
    banderas = (obligacion.aplica_indexacion_ipc, obligacion.interes_sobre_capital_indexado)
    session.close()
    return banderas


def _cantidad_audit_logs() -> int:
    session = session_module.get_session()
    cantidad = session.query(AuditLog).count()
    session.close()
    return cantidad


def test_proxy_sobrescribe_solo_las_dos_banderas_y_delega_el_resto():
    original = SimpleNamespace(
        id=7, concepto="Capital", aplica_indexacion_ipc=True, interes_sobre_capital_indexado=True
    )

    proxy = ObligacionVistaSensibilidad(
        original, aplica_indexacion_ipc=False, interes_sobre_capital_indexado=False
    )

    assert proxy.aplica_indexacion_ipc is False
    assert proxy.interes_sobre_capital_indexado is False
    assert proxy.id == 7
    assert proxy.concepto == "Capital"
    # El objeto original no se toca.
    assert original.aplica_indexacion_ipc is True
    assert original.interes_sobre_capital_indexado is True


def test_proxy_es_de_solo_lectura():
    original = SimpleNamespace(concepto="Capital")
    proxy = ObligacionVistaSensibilidad(
        original, aplica_indexacion_ipc=False, interes_sobre_capital_indexado=False
    )

    with pytest.raises(AttributeError):
        proxy.concepto = "Otro"
    assert original.concepto == "Capital"


def test_sin_indexacion_quita_la_indexacion_y_no_toca_la_base_de_datos():
    expediente_id = _expediente_civil(
        aplica_indexacion_ipc=True, interes_sobre_capital_indexado=True
    )

    resultado = liquidar_vista_sensibilidad(expediente_id, FECHA_CORTE, con_indexacion=False)

    assert "INDEXATION" not in {item.balance.event_type for item in resultado.items}
    assert resultado.final_balance().indexation == Decimal("0.00")
    assert resultado.final_balance().principal == Decimal("1000000.00")
    # A mano: 6% anual lineal simple sobre el capital historico, 1.000.000 x 0,06 /
    # 365 = 164,3835... -> 164,38 diarios (politica LEGADA_DIARIA_REDONDEADA) x 548
    # dias (2024-07-01 -> 2025-12-31: 365 + 183) = 90.080,24.
    # Sprint 131 (bloque B): un solo redondeo por tramo; antes 90080.24.
    assert resultado.final_balance().interest == Decimal("90082.19")
    assert _banderas_guardadas(expediente_id) == (True, True)
    assert _cantidad_audit_logs() == 0


def test_con_indexacion_agrega_la_indexacion_ipc_y_no_toca_la_base_de_datos():
    expediente_id = _expediente_civil(
        aplica_indexacion_ipc=False, interes_sobre_capital_indexado=False
    )

    resultado = liquidar_vista_sensibilidad(expediente_id, FECHA_CORTE, con_indexacion=True)

    # Mismo capital/fechas que
    # tests/views/expediente_detalle/::test_liquidar_area_civil_con_indexacion_ipc_...
    # (indice IPC mensual real, Sprint 80): 61933.78.
    assert resultado.final_balance().indexation == Decimal("61933.78")
    assert _banderas_guardadas(expediente_id) == (False, False)
    assert _cantidad_audit_logs() == 0


def test_con_indexacion_conserva_el_interes_sobre_capital_indexado_guardado():
    # "Con indexación" solo enciende aplica_indexacion_ipc; la eleccion de Suma
    # Única (interes_sobre_capital_indexado) sigue siendo la guardada.
    original = SimpleNamespace(aplica_indexacion_ipc=False, interes_sobre_capital_indexado=True)
    from app.services.vista_sensibilidad_indexacion import obligaciones_para_vista_sensibilidad

    (proxy,) = obligaciones_para_vista_sensibilidad([original], con_indexacion=True)
    assert proxy.aplica_indexacion_ipc is True
    assert proxy.interes_sobre_capital_indexado is True

    (proxy_sin,) = obligaciones_para_vista_sensibilidad([original], con_indexacion=False)
    assert proxy_sin.aplica_indexacion_ipc is False
    assert proxy_sin.interes_sobre_capital_indexado is False


def test_vista_civil_con_interes_del_6_no_trae_el_banner_de_no_suma():
    expediente_id = _expediente_civil(
        aplica_indexacion_ipc=False, interes_sobre_capital_indexado=True
    )

    for con_indexacion in (False, True):
        resultado = liquidar_vista_sensibilidad(
            expediente_id, FECHA_CORTE, con_indexacion=con_indexacion
        )
        assert BANNER_VISTAS_NO_SUMABLES not in resultado.alertas


def test_vista_laboral_trae_el_banner_de_vistas_no_sumables():
    from unittest.mock import patch

    estrategia = SimpleNamespace(liquidar=lambda **kw: _resultado_vacio())
    obligacion = SimpleNamespace(
        aplica_indexacion_ipc=True,
        interes_sobre_capital_indexado=False,
        pacto_expreso_indexacion=False,
    )
    with (
        patch(
            "app.services.vista_sensibilidad_indexacion.cargar_datos_de_liquidacion",
            return_value=([obligacion], [], "LABORAL"),
        ),
        patch(
            "app.services.vista_sensibilidad_indexacion.AreaRegistry.get_strategy",
            return_value=estrategia,
        ),
    ):
        for con_indexacion in (False, True):
            resultado = liquidar_vista_sensibilidad(1, FECHA_CORTE, con_indexacion=con_indexacion)
            assert resultado.alertas == [BANNER_VISTAS_NO_SUMABLES]


def _resultado_vacio():
    from app.engine.liquidation.result import LiquidationResult

    return LiquidationResult(items=[], alertas=[])


def _alertas_comercial(pacto_expreso_indexacion: bool, con_indexacion: bool) -> list:
    from unittest.mock import patch

    estrategia = SimpleNamespace(liquidar=lambda **kw: _resultado_vacio())
    obligacion = SimpleNamespace(
        aplica_indexacion_ipc=True,
        interes_sobre_capital_indexado=False,
        pacto_expreso_indexacion=pacto_expreso_indexacion,
    )
    with (
        patch(
            "app.services.vista_sensibilidad_indexacion.cargar_datos_de_liquidacion",
            return_value=([obligacion], [], "COMERCIAL"),
        ),
        patch(
            "app.services.vista_sensibilidad_indexacion.AreaRegistry.get_strategy",
            return_value=estrategia,
        ),
    ):
        return liquidar_vista_sensibilidad(1, FECHA_CORTE, con_indexacion=con_indexacion).alertas


def test_vista_comercial_con_pacto_expreso_no_trae_el_banner_en_ninguna_vista():
    for con_indexacion in (False, True):
        assert BANNER_VISTAS_NO_SUMABLES not in _alertas_comercial(True, con_indexacion)


def test_vista_comercial_sin_pacto_trae_el_banner_en_las_dos_vistas():
    for con_indexacion in (False, True):
        assert _alertas_comercial(False, con_indexacion) == [BANNER_VISTAS_NO_SUMABLES]


def _alertas_con_orden(area: str, orden: str | None, con_indexacion: bool) -> list[str]:
    from unittest.mock import patch

    estrategia = SimpleNamespace(liquidar=lambda **kw: _resultado_vacio())
    obligacion = SimpleNamespace(
        aplica_indexacion_ipc=True,
        interes_sobre_capital_indexado=False,
        pacto_expreso_indexacion=False,
    )
    with (
        patch(
            "app.services.vista_sensibilidad_indexacion.cargar_datos_de_liquidacion",
            return_value=([obligacion], [], area),
        ),
        patch(
            "app.services.vista_sensibilidad_indexacion.AreaRegistry.get_strategy",
            return_value=estrategia,
        ),
    ):
        return liquidar_vista_sensibilidad(
            1, FECHA_CORTE, con_indexacion=con_indexacion, orden_expresa=orden
        ).alertas


def test_vista_pensional_trae_el_banner_de_vistas_no_sumables():
    for con_indexacion in (False, True):
        assert _alertas_con_orden("PENSIONAL", None, con_indexacion) == [BANNER_VISTAS_NO_SUMABLES]


def test_vista_con_orden_expresa_imprime_la_orden_y_no_el_banner():
    for con_indexacion in (False, True):
        alertas = _alertas_con_orden("LABORAL", "Sentencia 12/2026, num. 3", con_indexacion)
        assert BANNER_VISTAS_NO_SUMABLES not in alertas
        assert alertas == [
            "Suma de indexación e intereses moratorios por orden expresa de la providencia: "
            "Sentencia 12/2026, num. 3"
        ]


def test_orden_expresa_del_expediente_lee_la_orden_guardada():
    from app.services.vista_sensibilidad_indexacion import orden_expresa_del_expediente

    expediente_id = _expediente_civil(True, False)
    assert orden_expresa_del_expediente(expediente_id) is None

    session = session_module.get_session()
    session.get(Expediente, expediente_id).orden_suma_indexacion = "Sentencia 12/2026, num. 3"
    session.commit()
    session.close()

    assert orden_expresa_del_expediente(expediente_id) == "Sentencia 12/2026, num. 3"


def test_vista_usa_la_orden_guardada_en_el_expediente_si_no_se_pasa_otra():
    from unittest.mock import patch

    with patch(
        "app.services.vista_sensibilidad_indexacion.orden_expresa_del_expediente",
        return_value="Auto del 05/01/2026",
    ):
        estrategia = SimpleNamespace(liquidar=lambda **kw: _resultado_vacio())
        obligacion = SimpleNamespace(
            aplica_indexacion_ipc=True,
            interes_sobre_capital_indexado=False,
            pacto_expreso_indexacion=False,
        )
        with (
            patch(
                "app.services.vista_sensibilidad_indexacion.cargar_datos_de_liquidacion",
                return_value=([obligacion], [], "LABORAL"),
            ),
            patch(
                "app.services.vista_sensibilidad_indexacion.AreaRegistry.get_strategy",
                return_value=estrategia,
            ),
        ):
            alertas = liquidar_vista_sensibilidad(1, FECHA_CORTE, con_indexacion=True).alertas
    assert alertas == [
        "Suma de indexación e intereses moratorios por orden expresa de la providencia: "
        "Auto del 05/01/2026"
    ]
