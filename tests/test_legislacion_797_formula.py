"""Fórmula de la tasa de reemplazo de la Ley 797/2003, art. 10.

Regla vigente (modifica el art. 34 de la Ley 100/1993):

    r = 65,5 - 0,5 * s        (s = IBL expresado en salarios mínimos), piso 55 %
    +1,5 puntos por cada 50 semanas sobre las 1.300
    tope = r + 15 puntos (baja de 80 % a 70,5 % con el ingreso), nunca > 80 %

Estos tests fijan valores exactos para s = 1, 4, 10 y 20 a 1.300 semanas,
más los incrementos por semanas, los topes, el piso y la garantía de que no
se vuelve a la interpolación por tramos.

Nombres con la convención test_<unidad>_<escenario>_<resultado>.
"""

from src.core.pension.legislacion import (
    SMLMV_HISTORICO,
    calcular_tasa_reemplazo_vigente,
)

ANIO = 2026
SMLMV = SMLMV_HISTORICO[ANIO]


def _ibl(salarios_minimos: float) -> float:
    return salarios_minimos * SMLMV


def test_legislacion_797_s1_1300_tasa_65_por_ciento():
    """s = 1 SMLMV a 1.300 semanas -> 65,0 %."""
    tasa = calcular_tasa_reemplazo_vigente(1300, _ibl(1), ANIO)
    assert abs(tasa - 0.650) < 1e-9


def test_legislacion_797_s4_1300_tasa_63_5_por_ciento():
    """s = 4 SMLMV a 1.300 semanas -> 63,5 % (NO 60 % de la interpolación vieja)."""
    tasa = calcular_tasa_reemplazo_vigente(1300, _ibl(4), ANIO)
    assert abs(tasa - 0.635) < 1e-9


def test_legislacion_797_s10_1300_tasa_60_5_por_ciento():
    """s = 10 SMLMV a 1.300 semanas -> 60,5 %."""
    tasa = calcular_tasa_reemplazo_vigente(1300, _ibl(10), ANIO)
    assert abs(tasa - 0.605) < 1e-9


def test_legislacion_797_s20_1300_tasa_55_5_por_ciento():
    """s = 20 SMLMV a 1.300 semanas -> 55,5 % (aún sobre el piso de 55 %)."""
    tasa = calcular_tasa_reemplazo_vigente(1300, _ibl(20), ANIO)
    assert abs(tasa - 0.555) < 1e-9


def test_legislacion_797_s30_1300_piso_55_por_ciento():
    """s = 30 SMLMV: la fórmula daría 50,5 %, pero el piso legal es 55 %."""
    tasa = calcular_tasa_reemplazo_vigente(1300, _ibl(30), ANIO)
    assert abs(tasa - 0.550) < 1e-9


def test_legislacion_797_s1_incremento_por_semanas():
    """s = 1: +1,5 puntos por cada 50 semanas sobre 1.300."""
    base = calcular_tasa_reemplazo_vigente(1300, _ibl(1), ANIO)
    t1350 = calcular_tasa_reemplazo_vigente(1350, _ibl(1), ANIO)
    t1400 = calcular_tasa_reemplazo_vigente(1400, _ibl(1), ANIO)
    assert abs((t1350 - base) - 0.015) < 1e-9  # un tramo de 50 -> +1,5 pp
    assert abs((t1400 - base) - 0.030) < 1e-9  # dos tramos -> +3,0 pp


def test_legislacion_797_s1_1800_tope_80_por_ciento():
    """s = 1 con 1.800 semanas: tope global de 80 %."""
    tasa = calcular_tasa_reemplazo_vigente(1800, _ibl(1), ANIO)
    assert abs(tasa - 0.800) < 1e-9


def test_legislacion_797_s20_1800_tope_70_5_por_ciento():
    """s = 20 con 1.800 semanas: tope r+15 = 70,5 %, no 80 %."""
    tasa = calcular_tasa_reemplazo_vigente(1800, _ibl(20), ANIO)
    assert abs(tasa - 0.705) < 1e-9


def test_legislacion_797_bajo_1300_cero():
    """Menos de 1.300 semanas: no hay tasa (0 %)."""
    assert calcular_tasa_reemplazo_vigente(1299, _ibl(1), ANIO) == 0.0


def test_legislacion_797_no_interpola_por_tramos():
    """Guardia: la interpolación por tramos NO debe volver.

    La implementación vieja devolvía 60 % exacto en s = 4 (tramo 1-4 SMLMV)
    y 55 % exacto en s = 10 (tramo 4-10). La fórmula legal da 63,5 % y 60,5 %.
    Si alguien reintroduce la interpolación, este test falla.
    """
    t4 = calcular_tasa_reemplazo_vigente(1300, _ibl(4), ANIO)
    t10 = calcular_tasa_reemplazo_vigente(1300, _ibl(10), ANIO)
    assert abs(t4 - 0.600) > 1e-6, "volvió la interpolación por tramos (s=4 dio 60 %)"
    assert abs(t10 - 0.550) > 1e-6, "volvió la interpolación por tramos (s=10 dio 55 %)"
