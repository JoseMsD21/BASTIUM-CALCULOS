from datetime import date

import pytest

from database.models import AreaDerecho


def test_serializar_y_deserializar_son_inversas():
    from app.services.areas_parametro import deserializar_areas, serializar_areas

    areas = [AreaDerecho.CIVIL_FAMILIA, AreaDerecho.LABORAL]
    texto = serializar_areas(areas)
    assert deserializar_areas(texto) == areas


def test_serializar_rechaza_lista_vacia():
    from app.services.areas_parametro import serializar_areas

    with pytest.raises(ValueError):
        serializar_areas([])


def test_serializar_guarda_como_lista_json_de_codigos():
    from app.services.areas_parametro import serializar_areas

    texto = serializar_areas([AreaDerecho.CIVIL_FAMILIA, AreaDerecho.LABORAL])
    assert texto == '["CIVIL_FAMILIA", "LABORAL"]'


def test_area_unidad_por_clave_cubre_las_41_claves_del_catalogo():
    """39 claves del Sprint 57 + IPC_VARIACION_ANUAL (Sprint 58, dato crudo
    del que se deriva IPC_INDICE_ACUMULADO -- ver CLAVE_CRUDA_DE) +
    AUXILIO_TRANSPORTE (Sprint 96, seguimiento)."""
    from app.services.areas_parametro import AREA_UNIDAD_POR_CLAVE
    from app.services.parametro_service import CATALOGO_PARAMETROS

    assert set(AREA_UNIDAD_POR_CLAVE.keys()) == set(CATALOGO_PARAMETROS.keys())
    assert len(AREA_UNIDAD_POR_CLAVE) == 41


def test_area_unidad_por_clave_cada_entrada_tiene_al_menos_un_area_y_una_unidad():
    from app.services.areas_parametro import AREA_UNIDAD_POR_CLAVE

    for clave, (areas, unidad) in AREA_UNIDAD_POR_CLAVE.items():
        assert len(areas) >= 1, f"{clave} sin area"
        assert all(isinstance(area, AreaDerecho) for area in areas), clave
        assert unidad.strip(), f"{clave} sin unidad"


def test_area_unidad_por_clave_casos_conocidos_de_la_spec():
    from app.services.areas_parametro import AREA_UNIDAD_POR_CLAVE

    assert AREA_UNIDAD_POR_CLAVE["USURA_MULTIPLICADOR"] == ([AreaDerecho.COMERCIAL], "veces")
    assert AREA_UNIDAD_POR_CLAVE["PRESCRIPCION_EJECUTIVA_MESES"] == (
        [
            AreaDerecho.CIVIL_FAMILIA,
            AreaDerecho.COMERCIAL,
            AreaDerecho.LABORAL,
            AreaDerecho.SANCIONATORIO,
            AreaDerecho.HONORARIOS,
            AreaDerecho.TRIBUTARIO,
        ],
        "meses",
    )
    assert AREA_UNIDAD_POR_CLAVE["SMLMV"] == (
        [
            AreaDerecho.CIVIL_FAMILIA,
            AreaDerecho.LABORAL,
            AreaDerecho.SANCIONATORIO,
            AreaDerecho.COMERCIAL,
            AreaDerecho.HONORARIOS,
        ],
        "COP",
    )
    assert AREA_UNIDAD_POR_CLAVE["AUXILIO_TRANSPORTE"] == ([AreaDerecho.LABORAL], "COP")
    assert AREA_UNIDAD_POR_CLAVE["CADUCIDAD_ENRIQUECIMIENTO_SIN_CAUSA_MESES"] == (
        [AreaDerecho.CIVIL_FAMILIA, AreaDerecho.COMERCIAL],
        "meses",
    )


def test_opciones_civil_familia_incluye_ejecutiva_y_ordinaria_no_cambiaria():
    from app.services.areas_parametro import opciones_tipo_accion_proceso_por_area

    valores = {
        valor for valor, _ in opciones_tipo_accion_proceso_por_area(AreaDerecho.CIVIL_FAMILIA)
    }
    assert "ejecutiva" in valores
    assert "ordinaria" in valores
    assert "cambiaria_directa" not in valores


def test_opciones_comercial_incluye_cambiarias_y_caducidades_no_ordinaria():
    from app.services.areas_parametro import opciones_tipo_accion_proceso_por_area

    valores = {valor for valor, _ in opciones_tipo_accion_proceso_por_area(AreaDerecho.COMERCIAL)}
    assert "cambiaria_directa" in valores
    assert "cambiaria_regreso_tenedor" in valores
    assert "cambiaria_regreso_entre_obligados" in valores
    assert "CHEQUES" in valores
    assert "IMPUGNACION_INEFICACIA_SOCIETARIA" in valores
    assert "ordinaria" not in valores


def test_opciones_honorarios_incluye_solo_su_prescripcion_propia():
    from app.services.areas_parametro import opciones_tipo_accion_proceso_por_area

    valores = {valor for valor, _ in opciones_tipo_accion_proceso_por_area(AreaDerecho.HONORARIOS)}
    assert "honorarios_profesionales" in valores
    assert "CHEQUES" not in valores


def test_cada_opcion_trae_una_etiqueta_legible_no_vacia():
    from app.services.areas_parametro import opciones_tipo_accion_proceso_por_area

    for _valor, etiqueta in opciones_tipo_accion_proceso_por_area(AreaDerecho.COMERCIAL):
        assert etiqueta.strip() != ""


# Hallazgo del despacho (01/12/2026): el abogado elige el proceso y el sistema deduce
# el término. Sin base de datos se usa el plazo del catálogo y se omite la fecha.
def test_descripcion_termino_por_defecto_es_prescripcion_ejecutiva(monkeypatch):
    from app.services import areas_parametro, parametro_service

    def _sin_base(*_args, **_kwargs):
        raise RuntimeError("sin base")

    monkeypatch.setattr(parametro_service, "get_parametro", _sin_base)

    texto = areas_parametro.descripcion_termino(None, date(2024, 1, 1))
    assert texto == "Prescripción de 5 años (Código Civil, art. 2536)."


def test_descripcion_termino_de_titulo_valor_y_cheque(monkeypatch):
    from app.services import areas_parametro, parametro_service

    def _sin_base(*_args, **_kwargs):
        raise RuntimeError("sin base")

    monkeypatch.setattr(parametro_service, "get_parametro", _sin_base)

    assert areas_parametro.descripcion_termino("cambiaria_directa", date(2024, 1, 1)) == (
        "Prescripción de 3 años (Código de Comercio, art. 789)."
    )
    assert areas_parametro.descripcion_termino("CHEQUES", date(2024, 1, 1)) == (
        "Caducidad de 6 meses (Código de Comercio, art. 730)."
    )


def test_ninguna_etiqueta_le_pregunta_al_abogado_por_la_prescripcion():
    from app.services.areas_parametro import opciones_tipo_accion_proceso_por_area

    for area in AreaDerecho:
        for _valor, etiqueta in opciones_tipo_accion_proceso_por_area(area):
            assert "prescripci" not in etiqueta.lower()
            assert "caducidad" not in etiqueta.lower()


def test_laboral_ofrece_las_acciones_con_termino_propio_de_la_ley_2452():
    from app.services.areas_parametro import opciones_tipo_accion_proceso_por_area

    valores = {valor for valor, _ in opciones_tipo_accion_proceso_por_area(AreaDerecho.LABORAL)}
    assert {
        "LABORAL_FUERO_SINDICAL_TRABAJADOR",
        "LABORAL_FUERO_SINDICAL_EMPLEADOR",
        "LABORAL_ESTABILIDAD_REFORZADA",
    } <= valores
    otras = opciones_tipo_accion_proceso_por_area(AreaDerecho.COMERCIAL)
    assert not any(valor.startswith("LABORAL_") for valor, _ in otras)


def test_descripcion_termino_laboral_usa_el_regimen_de_la_fecha_de_radicacion():
    from app.services.areas_parametro import descripcion_termino

    nuevo = descripcion_termino(
        "LABORAL_FUERO_SINDICAL_TRABAJADOR", date(2026, 5, 4), hoy=date(2026, 6, 1)
    )
    assert nuevo.startswith(
        "Prescripción de 1 año (Ley 2452 de 2025, art. 298). Vence el 04/05/2027."
    )
    anterior = descripcion_termino(
        "LABORAL_FUERO_SINDICAL_TRABAJADOR", date(2026, 1, 10), hoy=date(2026, 2, 1)
    )
    assert anterior.startswith(
        "Prescripción de 2 meses (Ley 2452 de 2025, art. 298). Vence el 10/03/2026."
    )
    estabilidad = descripcion_termino(
        "LABORAL_ESTABILIDAD_REFORZADA", date(2026, 5, 4), hoy=date(2026, 6, 1)
    )
    assert "2 años" in estabilidad and "art. 300" in estabilidad


def test_descripcion_termino_laboral_con_fechas_registradas():
    from app.services.areas_parametro import descripcion_termino

    texto = descripcion_termino(
        "LABORAL_FUERO_SINDICAL_TRABAJADOR",
        date(2026, 5, 4),
        hoy=date(2026, 2, 1),
        fecha_radicacion_demanda=date(2026, 6, 1),
        fecha_reclamo_escrito=date(2026, 9, 1),
        dias_suspension=0,
    )

    assert "Prescripción de 1 año" in texto
    assert "Vence el 01/09/2027." in texto
    assert "fecha de radicación registrada" in texto
    assert "fecha de hoy" not in texto


def test_descripcion_termino_laboral_sin_radicacion_sigue_usando_hoy():
    from app.services.areas_parametro import descripcion_termino

    texto = descripcion_termino(
        "LABORAL_FUERO_SINDICAL_TRABAJADOR", date(2026, 5, 4), hoy=date(2026, 2, 1)
    )

    assert "fecha de hoy como radicación" in texto


def test_tributario_ofrece_el_cobro_coactivo_con_termino_propio():
    from app.services.areas_parametro import opciones_tipo_accion_proceso_por_area

    valores = {valor for valor, _ in opciones_tipo_accion_proceso_por_area(AreaDerecho.TRIBUTARIO)}
    assert "TRIBUTARIO_COBRO_COACTIVO" in valores
    for area in (AreaDerecho.COMERCIAL, AreaDerecho.LABORAL):
        otras = {valor for valor, _ in opciones_tipo_accion_proceso_por_area(area)}
        assert "TRIBUTARIO_COBRO_COACTIVO" not in otras


def test_descripcion_termino_cobro_coactivo_son_cinco_anios_del_art_817():
    from app.services.areas_parametro import descripcion_termino

    texto = descripcion_termino("TRIBUTARIO_COBRO_COACTIVO", date(2022, 3, 1))
    assert texto.startswith("Prescripción de 5 años (Estatuto Tributario, art. 817). Vence el")
    assert "01/03/2027" in texto
    bisiesto = descripcion_termino("TRIBUTARIO_COBRO_COACTIVO", date(2024, 2, 29))
    assert "28/02/2029" in bisiesto
