"""La indexacion al IPC sigue funcionando cuando la fecha de calculo supera el ultimo mes de la serie."""
from datetime import date

import pytest

from src.core.pension.calculator import PensionInput, calcular_pension
from src.core.pension.ibc import PeriodoCotizacion
from src.core.pension.ipc import indexar_ibc, obtener_ipc, ultima_fecha_ipc

ULTIMA = ultima_fecha_ipc()


def _entrada(ref: date) -> PensionInput:
    periodos = [PeriodoCotizacion(fecha_inicio=date(2016, 1, 1), fecha_fin=date(2020, 12, 31), ibc=2_000_000)]
    return PensionInput(
        fecha_nacimiento=date(1960, 5, 10),
        sexo="M",
        semanas_cotizadas=1400,
        periodos=periodos,
        fecha_referencia_ibl=ref,
    )


def test_ultima_fecha_ipc_es_un_mes_con_dato():
    assert ULTIMA is not None
    assert obtener_ipc(ULTIMA) > 0


def test_indexar_ibc_fecha_posterior_a_la_serie_usa_el_ultimo_mes_disponible():
    despues = date(ULTIMA.year + 1, 3, 15)
    esperado = indexar_ibc(2_000_000, date(2020, 12, 1), ULTIMA)
    assert esperado > 2_000_000
    assert indexar_ibc(2_000_000, date(2020, 12, 1), despues) == pytest.approx(esperado)


def test_ibl_con_fecha_posterior_a_la_serie_no_queda_sin_indexar():
    despues = date(ULTIMA.year + 1, 3, 15)
    assert calcular_pension(_entrada(despues)).ibl_calculado == pytest.approx(calcular_pension(_entrada(ULTIMA)).ibl_calculado)
    assert calcular_pension(_entrada(despues)).ibl_calculado > 2_000_000


def test_resultado_avisa_cuando_el_ipc_no_llega_a_la_fecha_de_calculo():
    despues = date(ULTIMA.year + 1, 3, 15)
    obs = " ".join(calcular_pension(_entrada(despues)).observaciones)
    assert "IPC disponible llega hasta" in obs
    assert "IPC disponible llega hasta" not in " ".join(calcular_pension(_entrada(date(2020, 1, 15))).observaciones)


def test_periodo_posterior_a_la_serie_se_deja_sin_indexar():
    assert indexar_ibc(3_000_000, date(ULTIMA.year + 1, 1, 1), date(ULTIMA.year + 1, 2, 1)) == 3_000_000


def test_fechas_dentro_de_la_serie_se_indexan_con_el_cociente_de_los_ipc():
    esperado = 2_000_000 * obtener_ipc(date(2022, 6, 1)) / obtener_ipc(date(2020, 12, 1))
    assert indexar_ibc(2_000_000, date(2020, 12, 1), date(2022, 6, 1)) == pytest.approx(esperado)


def test_el_aviso_del_ipc_no_aparece_sin_periodos():
    despues = date(ULTIMA.year + 1, 3, 15)
    entrada = PensionInput(fecha_nacimiento=date(1960, 5, 10), sexo="M", semanas_cotizadas=1400, periodos=[], fecha_referencia_ibl=despues)
    assert "IPC disponible llega hasta" not in " ".join(calcular_pension(entrada).observaciones)


def test_el_aviso_no_dice_que_actualizo_lo_que_no_pudo_indexar():
    despues = date(ULTIMA.year + 1, 3, 15)
    obs = " ".join(calcular_pension(_entrada(despues)).observaciones)
    assert "lo posterior no se indexa" in obs
