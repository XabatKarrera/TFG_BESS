"""Verificación 5: simulación de la batería (balance, rendimiento, límites, SOC)."""

import numpy as np
import pytest

from bess_research.bess_model import simulate_bess

PARAMS = dict(capacity_mwh=10.0, power_max_mw=5.0, eta_charge=0.95, eta_discharge=0.95,
              soc_min=0.1, soc_max=0.9, dt_h=1.0)


def _energy_balance_residual(df, soc0, p):
    e = np.concatenate([[soc0 * p["capacity_mwh"]], df.energy_mwh.to_numpy()])
    pw = df.power_mw.to_numpy()
    expected = np.where(pw < 0, -pw * p["dt_h"] * p["eta_charge"], -pw * p["dt_h"] / p["eta_discharge"])
    return np.abs(np.diff(e) - expected).max()


def test_energy_balance_and_limits():
    rng = np.random.default_rng(0)
    schedule = rng.uniform(-8, 8, size=48)          # incluye peticiones por encima de la nominal
    df = simulate_bess(soc_initial=0.5, power_schedule_mw=schedule, **PARAMS)
    assert _energy_balance_residual(df, 0.5, PARAMS) < 1e-9
    assert df.soc.between(0.1 - 1e-12, 0.9 + 1e-12).all()
    assert (df.power_mw.abs() <= 5.0 + 1e-12).all()


def test_power_is_curtailed_when_full():
    """Con la batería llena, una orden de carga no debe registrar potencia."""
    df = simulate_bess(soc_initial=0.9, power_schedule_mw=np.array([-5.0, -5.0]), **PARAMS)
    assert np.allclose(df.power_mw, 0.0)
    assert np.allclose(df.soc, 0.9)


def test_round_trip_efficiency():
    """Cargar y descargar la misma energía útil pierde (1 - eta_c * eta_d)."""
    df = simulate_bess(soc_initial=0.1, power_schedule_mw=np.array([-4.0, 4.0 * 0.95 * 0.95]), **PARAMS)
    assert df.soc.iloc[-1] == pytest.approx(0.1, abs=1e-9)


def test_invalid_inputs():
    with pytest.raises(ValueError):
        simulate_bess(soc_initial=0.95, power_schedule_mw=np.zeros(3), **PARAMS)
