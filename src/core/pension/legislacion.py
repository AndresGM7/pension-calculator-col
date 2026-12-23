"""Modulo de legislacion colombiana sobre pensiones de vejez.

FUENTES DE LAS TASAS DE REEMPLAZO:

1. LEY 100/1993 (original) - Art. 34:
   - 1,000 semanas cotizadas: 65% del IBL
   - 1,000-1,200 semanas: 65% + 2% cada 50 semanas
   - 1,200-1,400 semanas: 73% + 3% cada 50 semanas
   - Maximo: 85% del IBL

2. LEY 797/2003 (Art. 10, modifica Art. 34) - Vigente actual:
   - Para quienes cumplan 1,300 semanas: 55% a 65% del IBL (decreciente segun ingreso)
   - Por cada 50 semanas adicionales sobre 1,300: +1.5% del IBL
   - Maximo: 80% del IBL
   - Minimo: 1 SMLMV (salario minimo legal vigente)

3. DECRETO 1158/2020 - Reglamenta Ley 797

4. LEY 2381/2024 (Reforma Petro):
   - Cambio en edad de jubilacion para mujeres
   - Pilar contributivo y solidario

NOTA SOBRE DECRECIENTE SEGUN INGRESO:
"el porcentaje disminuye progresivamente a medida que aumenta el nivel de ingresos del afiliado;
 a mayor ganancia (medida en salarios minimos), menor es la tasa de reemplazo inicial"
"""
from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Literal


class RegimenPension(str, Enum):
    LEY_100_1993_ORIGINAL = "LEY_100_1993_ORIGINAL"
    LEY_797_2003_VIGENTE = "LEY_797_2003_VIGENTE"  # VIGENTE ACTUAL


@dataclass(frozen=True)
class ParametrosTasaReemplazo:
    """Parametros para calcular la tasa de reemplazo segun regimen legal."""
    regimen: RegimenPension
    semanas_minimas: int
    tasa_base_min: float  # Para menores ingresos
    tasa_base_max: float  # Para mayores ingresos
    incremento_por_50_semanas: float
    semanas_max_incremento: int
    tasa_maxima: float
    aplica_decreciente_por_ingreso: bool


# Parametros segun regimen
PARAMETROS_REGIMENES: dict[RegimenPension, ParametrosTasaReemplazo] = {
    RegimenPension.LEY_100_1993_ORIGINAL: ParametrosTasaReemplazo(
        regimen=RegimenPension.LEY_100_1993_ORIGINAL,
        semanas_minimas=1000,
        tasa_base_min=0.65,
        tasa_base_max=0.65,
        incremento_por_50_semanas=0.02,  # 2% cada 50 semanas
        semanas_max_incremento=1400,
        tasa_maxima=0.85,
        aplica_decreciente_por_ingreso=False,
    ),
    RegimenPension.LEY_797_2003_VIGENTE: ParametrosTasaReemplazo(
        regimen=RegimenPension.LEY_797_2003_VIGENTE,
        semanas_minimas=1300,
        tasa_base_min=0.55,  # 55% para altos ingresos
        tasa_base_max=0.65,  # 65% para bajos ingresos
        incremento_por_50_semanas=0.015,  # 1.5% cada 50 semanas
        semanas_max_incremento=1800,  # 50% adicional maximo
        tasa_maxima=0.80,
        aplica_decreciente_por_ingreso=True,
    ),
}


def calcular_tasa_ley_100_1993(semanas: int) -> float:
    """Tasa de reemplazo segun Ley 100/1993 ORIGINAL Art. 34.

    Formula escalonada (Art. 34 original):
    - 1,000 semanas: 65% del IBL
    - 1,000-1,200 semanas: +2% del IBL cada 50 semanas adicionales
    - 1,200-1,400 semanas: +3% del IBL cada 50 semanas adicionales
    - Maximo legal: 85% del IBL

    Ejemplos:
    - 1,000 sem -> 65%
    - 1,100 sem -> 65% + 2% = 67%
    - 1,200 sem -> 65% + 4% = 69%
    - 1,300 sem -> 69% + 6% = 75%
    - 1,400 sem -> 75% + 12% = 85% (tope)
    - 1,500 sem -> 85% (cap)
    """
    if semanas < 1000:
        return 0.0

    # Base: 65% a 1,000 semanas
    tasa = 0.65

    # Primer escalon: 1,000-1,200 semanas, +2% cada 50 sem
    if semanas >= 1000:
        semanas_primer_escalon = min(semanas, 1200) - 1000
        incrementos_primer = max(0, semanas_primer_escalon // 50)
        tasa += incrementos_primer * 0.02

    # Segundo escalon: 1,200-1,400 semanas, +3% cada 50 sem
    if semanas > 1200:
        semanas_segundo_escalon = min(semanas, 1400) - 1200
        incrementos_segundo = max(0, semanas_segundo_escalon // 50)
        tasa += incrementos_segundo * 0.03

    # Tope legal: 85% (Art. 34 Ley 100/1993)
    return min(tasa, 0.85)


# Salarios minimos legales vigentes (referencia historica)
SMLMV_HISTORICO: dict[int, int] = {
    2020: 877_803,
    2021: 908_526,
    2022: 1_000_000,
    2023: 1_160_000,
    2024: 1_300_000,
    2025: 1_423_500,
    2026: 1_750_905,  # Decreto 1469 del 29-12-2025, art. 1
}


def smlmv_vigente(anio: int) -> int:
    """SMLMV del anio; fuera de la tabla usa el dato oficial mas cercano."""
    primero, ultimo = min(SMLMV_HISTORICO), max(SMLMV_HISTORICO)
    return SMLMV_HISTORICO[min(max(anio, primero), ultimo)]


def calcular_tasa_reemplazo_vigente(
    semanas_cotizadas: int,
    ibl_promedio: float,
    anio_calculo: int = 2026,
) -> float:
    """Calcula la tasa de reemplazo segun Ley 797/2003 vigente.

    Args:
        semanas_cotizadas: total de semanas cotizadas
        ibl_promedio: IBL promedio (ya indexado al IPC)
        anio_calculo: anio del calculo (para SMLMV)

    Returns:
        tasa de reemplazo (0.0 a 0.80)
    """
    params = PARAMETROS_REGIMENES[RegimenPension.LEY_797_2003_VIGENTE]

    if semanas_cotizadas < params.semanas_minimas:
        return 0.0

    # Determinar SMLMV del anio
    smlmv = smlmv_vigente(anio_calculo)

    # Ley 797/2003, art. 10 (que modifica el art. 34 de la Ley 100):
    #   r = 65,5 - 0,5 * s   (en %), con s = IBL expresado en salarios minimos,
    #   con piso del 55 %.
    s = ibl_promedio / smlmv if smlmv > 0 else 1.0
    tasa_base_pct = max(55.0, 65.5 - 0.5 * s)

    # Tope maximo: r + 15 puntos, que baja de 80 % a 70,5 % segun el ingreso
    # (r + 15), y nunca supera el 80 %.
    tope_pct = min(tasa_base_pct + 15.0, 80.0)

    # Por cada 50 semanas sobre las 1.300, suma 1,5 puntos porcentuales.
    semanas_extra = max(0, semanas_cotizadas - params.semanas_minimas)
    incrementos = semanas_extra // 50
    tasa_pct = tasa_base_pct + incrementos * (params.incremento_por_50_semanas * 100)

    # Tope maximo (dependiente del ingreso, nunca > 80 %)
    tasa_pct = min(tasa_pct, tope_pct)

    return tasa_pct / 100.0


# === Ejemplo ===
if __name__ == "__main__":
    # Afiliado: 1,289 semanas, IBL ~17.6M
    ibl_afiliado = 17_616_091
    print("=== Calculo de tasa de reemplazo (Ley 797/2003 vigente) ===")
    print(f"Para 1,289 semanas (NO califica):")
    tasa = calcular_tasa_reemplazo_vigente(1289, ibl_afiliado)
    print(f"  Tasa: {tasa*100:.1f}%")
    print()
    print(f"Para 1,300 semanas (minimo):")
    tasa = calcular_tasa_reemplazo_vigente(1300, ibl_afiliado)
    print(f"  Tasa: {tasa*100:.1f}% (sobre IBL de {ibl_afiliado:,.0f})")
    print()
    print(f"Para 1,800 semanas (maximo):")
    tasa = calcular_tasa_reemplazo_vigente(1800, ibl_afiliado)
    print(f"  Tasa: {tasa*100:.1f}%")
