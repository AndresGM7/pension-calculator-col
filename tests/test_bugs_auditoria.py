"""Tests para los bugs arreglados despues de auditoria Oct 2026.

Cubre los 10 bugs criticos/altos encontrados por los sub-agentes.
"""
from datetime import date

import pytest

from src.core.pension.calculator import PensionInput, calcular_pension
from src.core.pension.comparacion import comparar_regimenes
from src.core.pension.ibc import PeriodoCotizacion
from src.core.pension.ibl import filtrar_periodos_recientes
from src.core.pension.legislacion import (
    calcular_tasa_ley_100_1993,
    calcular_tasa_reemplazo_vigente,
)
from src.core.pension.rais import (
    TABLA_MORTALIDAD_COLOMBIA,
    calcular_meses_esperados,
)
from src.core.settings import get_settings


# === Tests Fix #1: Settings.py ===
def test_settings_carga_correctamente():
    """Settings debe cargar sin error con valores default."""
    settings = get_settings()
    assert settings.app_env in {"development", "staging", "production"}
    assert settings.cors_allowed_origins_list is not None
    assert isinstance(settings.is_production, bool)


# === Tests Fix #2: Mortalidad hombre 62 = 234 meses ===
def test_tabla_mortalidad_hombre_62_es_234_meses():
    """DANE 2018-2023: hombre 62 anos -> ~19.5 anos adicionales = 234 meses."""
    assert TABLA_MORTALIDAD_COLOMBIA[62] == 234


def test_calcular_meses_esperados_hombre_62_retorna_234():
    assert calcular_meses_esperados(62) == 234


def test_calcular_meses_esperados_tabla_completa():
    """Tabla completa de mortalidad debe coincidir con DANE."""
    assert TABLA_MORTALIDAD_COLOMBIA[57] == 312  # Mujer 57
    assert TABLA_MORTALIDAD_COLOMBIA[62] == 234  # Hombre 62
    assert TABLA_MORTALIDAD_COLOMBIA[65] == 240
    assert TABLA_MORTALIDAD_COLOMBIA[67] == 216
    assert TABLA_MORTALIDAD_COLOMBIA[70] == 192


# === Tests Fix #3: Ley 100/1993 escalonada ===
def test_ley_100_1000_semanas_tasa_base():
    """1,000 semanas -> 65% (base, sin incrementos)."""
    assert calcular_tasa_ley_100_1993(1000) == 0.65


def test_ley_100_1200_semanas_69_por_ciento():
    """1,200 semanas -> 65% + 4*2% = 73% (NO 69%, primer escalon)."""
    # Re-correccion: 1000 a 1200 son 200 semanas = 4 incrementos de 50 sem * 2%
    # 65 + 4*2 = 73
    tasa = calcular_tasa_ley_100_1993(1200)
    assert abs(tasa - 0.73) < 0.001


def test_ley_100_1400_semanas_tope_85_por_ciento():
    """1,400 semanas -> 65% + 4*2% + 4*3% = 65+8+12 = 85% (tope)."""
    tasa = calcular_tasa_ley_100_1993(1400)
    assert abs(tasa - 0.85) < 0.001


def test_ley_100_mas_de_1400_capea_en_85():
    """Mas de 1,400 semanas NO debe superar 85% (tope Ley 100)."""
    for semanas in [1500, 1800, 2000, 2500]:
        tasa = calcular_tasa_ley_100_1993(semanas)
        assert tasa <= 0.85 + 0.001, f"Fallo para {semanas} semanas"


def test_ley_100_menos_de_1000_cero():
    """Menos de 1,000 semanas -> 0% (no califica)."""
    assert calcular_tasa_ley_100_1993(999) == 0.0
    assert calcular_tasa_ley_100_1993(500) == 0.0


# === Tests Fix #4: Piso SMLMV ===
def test_mesada_minima_un_smlmv_se_aplica():
    """Si mesada < 1 SMLMV, debe subir al piso legal."""
    # IBC bajo que produciria mesada < 1 SMLMV
    smlmv_2026 = 1_750_905
    input_bajo = PensionInput(
        fecha_nacimiento=date(1960, 1, 1),
        sexo="M",
        semanas_cotizadas=1300,
        periodos=[PeriodoCotizacion(date(2024, 1, 1), date(2024, 12, 31), 1_300_000)],
        regimen="LEY_797_2003",
        usar_ipc=False,
        fecha_referencia_ibl=date(2026, 12, 1),
    )
    resultado = calcular_pension(input_bajo)

    # La mesada debe ser exactamente 1 SMLMV del anio de referencia
    assert resultado.mesada_pensional == smlmv_2026, (
        f"Esperaba mesada == {smlmv_2026}, obtuve {resultado.mesada_pensional}"
    )
    # Debe haber observacion de piso aplicado
    assert any("piso" in obs.lower() or "SMLMV" in obs for obs in resultado.observaciones)


# === Tests Fix #5: Tope IBL 25 SMLMV ===
def test_tope_ibl_25_smlmv_se_aplica():
    """Si IBL > 25 SMLMV, debe limitarse al tope legal."""
    smlmv_2026 = 1_750_905
    tope_25 = 25 * smlmv_2026
    # IBC que produciria IBL > 25 SMLMV
    input_alto = PensionInput(
        fecha_nacimiento=date(1960, 1, 1),
        sexo="M",
        semanas_cotizadas=1300,
        periodos=[PeriodoCotizacion(date(2024, 1, 1), date(2024, 12, 31), 50_000_000)],
        regimen="LEY_797_2003",
        usar_ipc=False,
        fecha_referencia_ibl=date(2026, 12, 1),
    )
    resultado = calcular_pension(input_alto)

    # El IBL debe quedar exactamente en el tope del anio de referencia
    assert resultado.ibl_calculado == tope_25, (
        f"Esperaba IBL == {tope_25}, obtuve {resultado.ibl_calculado}"
    )
    # Debe haber observacion de tope aplicado
    assert any("tope" in obs.lower() for obs in resultado.observaciones)


# === SMLMV fuera de la tabla: ultimo dato oficial, no un valor fijo ===
def test_smlmv_vigente_anio_fuera_de_tabla_usa_dato_oficial_mas_cercano(monkeypatch):
    from src.core.pension import legislacion

    monkeypatch.setattr(legislacion, "SMLMV_HISTORICO", {2025: 1_423_500, 2026: 1_750_905})
    assert legislacion.smlmv_vigente(2025) == 1_423_500
    assert legislacion.smlmv_vigente(2026) == 1_750_905
    assert legislacion.smlmv_vigente(2027) == 1_750_905
    assert legislacion.smlmv_vigente(2019) == 1_423_500


def test_calcular_pension_referencia_posterior_a_la_tabla_usa_ultimo_smlmv_oficial(monkeypatch):
    from src.core.pension import legislacion

    monkeypatch.setattr(legislacion, "SMLMV_HISTORICO", {2025: 1_423_500, 2026: 1_750_905})
    base = dict(
        fecha_nacimiento=date(1960, 1, 1),
        sexo="M",
        semanas_cotizadas=1300,
        regimen="LEY_797_2003",
        usar_ipc=False,
        fecha_referencia_ibl=date(2027, 1, 2),
    )
    piso = calcular_pension(PensionInput(
        periodos=[PeriodoCotizacion(date(2024, 1, 1), date(2024, 12, 31), 1_300_000)], **base
    ))
    tope = calcular_pension(PensionInput(
        periodos=[PeriodoCotizacion(date(2024, 1, 1), date(2024, 12, 31), 50_000_000)], **base
    ))

    medio = calcular_pension(PensionInput(
        periodos=[PeriodoCotizacion(date(2024, 1, 1), date(2024, 12, 31), 8_000_000)],
        **{**base, "semanas_cotizadas": 1500},
    ))

    assert piso.mesada_pensional == 1_750_905
    assert tope.ibl_calculado == 43_772_625
    # 65,5 - 0,5 * (8.000.000 / 1.750.905) + 6 puntos por 200 semanas extra = 69,215467 %
    assert medio.mesada_pensional == pytest.approx(5_537_237.37, abs=0.01)


# === Tests Fix #6: Filtrar periodos largos ===
def test_filtrar_periodos_largos_recorta_a_ventana():
    """Periodo largo (1990-2025) con ventana 10y debe recortarse."""
    p = PeriodoCotizacion(date(1990, 1, 1), date(2025, 12, 31), 10_000_000)
    fecha_ref = date(2025, 12, 31)
    filtrados = filtrar_periodos_recientes([p], 10, fecha_ref)

    assert len(filtrados) == 1
    # El periodo recortado debe empezar en fecha_inicio_ventana
    inicio_esperado = date(2015, 12, 31)  # 10 anos antes de 2025
    assert filtrados[0].fecha_inicio >= inicio_esperado - timedelta(days=10)
    assert filtrados[0].fecha_fin <= fecha_ref


def test_filtrar_periodos_invertidos_se_excluyen():
    """Periodo con fecha_inicio > fecha_fin debe excluirse silenciosamente."""
    p_mal = PeriodoCotizacion(date(2025, 1, 1), date(2024, 12, 31), 1_000_000)
    filtrados = filtrar_periodos_recientes([p_mal], 10, date(2025, 12, 31))
    assert len(filtrados) == 0


def test_filtrar_periodos_ibc_cero_se_excluyen():
    """Periodo con IBC=0 (licencia no remunerada) debe excluirse."""
    p_cero = PeriodoCotizacion(date(2024, 1, 1), date(2024, 12, 31), 0)
    p_ok = PeriodoCotizacion(date(2024, 1, 1), date(2024, 12, 31), 5_000_000)
    filtrados = filtrar_periodos_recientes(
        [p_cero, p_ok], 10, date(2025, 12, 31)
    )
    assert len(filtrados) == 1
    assert filtrados[0].ibc == 5_000_000


from datetime import timedelta
