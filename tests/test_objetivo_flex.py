"""B2 (R1-2): la energía que el cliente deja de consumir no es ahorro de la red en la función objetivo.

Comprueba, sobre un modelo mínimo (1 candidato, 2 horas, red linealizada de juguete), que reducir
1 MWh de demanda cambia el objetivo exactamente en π_flex + π·(1 + ∂P_grid/∂P), es decir:
  - sin pérdidas (∂P_grid/∂P = −1): solo el pago al proveedor, π_flex;
  - con pérdidas: el pago menos el ahorro de pérdidas valorado al precio de la energía.
Así queda demostrado que la Ec. (1) del artículo es  π̄ (P_grid + Σ P^flex) + π_flex Σ P^flex.
También comprueba lo mismo para el desplazamiento del VE (Pdn/Pup).
"""
import numpy as np
import pandas as pd
import pyomo.environ as pyo
import pytest

from bess_research import optimization as opt

T = 2
PRICE = np.array([76.99, 76.99])
PI_FLEX = 25.0
PI_SHIFT = 5.0


class _Lin:
    """Linealización mínima con la misma interfaz que Linearization (1 candidato, 1 nudo, 1 elemento)."""
    def __init__(self, dp_grid: float):
        self.candidates = np.array([10])
        self.v0 = np.ones((T, 1))
        self.dv = np.zeros((T, 1, 1))
        self.loading0 = np.full((T, 1), 50.0)
        self.dloading = np.zeros((T, 1, 1))
        self.dloading_p = None
        self.p_ref = np.zeros((T, 1))
        self.p_grid0 = np.full(T, 10.0)
        self.dp_grid = np.full((T, 1), dp_grid)


def _scenario(flex: bool, shift: bool) -> dict:
    return {
        "battery": {"p_max_mw": 1.0, "e_max_mwh": 4.0, "efficiency_charge": 0.95, "efficiency_discharge": 0.95,
                    "max_sites": 1, "e_to_p_min_h": 1.0, "e_to_p_max_h": 4.0, "soc_min": 0.1, "soc_max": 0.9,
                    "soc_initial": 0.5, "relax_complementarity": True},
        "costs": {"discount_rate": 0.0658, "lifetime_years": 15, "capex_energy_eur_per_mwh": 128e3,
                  "capex_power_eur_per_mw": 75e3, "capex_fixed_eur_per_site": 98e3, "degradation_eur_per_mwh": 33.0,
                  "penalty_voltage_eur_per_pu_h": 1e6, "penalty_loading_eur_per_percent_h": 1e5},
        "limits": {"loading_max_percent": 80.0, "v_min_pu": 0.93, "v_max_pu": 1.07},
        "time": {"timestep_hours": 1.0},
        "linearization": {},
        "flexibility": {"enabled": flex, "buses": [10], "max_mw": 2.0, "price_eur_mwh": PI_FLEX},
        "ev_shift": {"enabled": shift, "buses": [10], "window": [0, 24], "price_eur_mwh": PI_SHIFT},
    }


def _modelo(monkeypatch, dp_grid, flex=True, shift=False):
    # Demanda y recarga del VE del nudo: 5 MW constantes (no hace falta la red real)
    monkeypatch.setattr(opt, "bus_demand_mw", lambda net, prof, buses, cats=None: np.full((T, len(buses)), 5.0))
    idx = pd.date_range("2025-01-01", periods=T, freq="h", tz="Europe/Madrid")
    prof = pd.DataFrame({"price_eur_mwh": PRICE}, index=idx)
    m = opt.build_model(_Lin(dp_grid), prof, _scenario(flex, shift), net=object())
    for v in m.component_data_objects(pyo.Var):
        v.set_value(0, skip_validation=True)
    return m


def _coste_red(m) -> float:
    """Términos del objetivo que dependen de la reducción: energía, pago de flexibilidad y desplazamiento."""
    return pyo.value(m.energy_cost + m.flex_cost + m.shift_cost)


@pytest.mark.parametrize("dp_grid", [-1.0, -1.03])
def test_reduccion_no_ahorra_energia(monkeypatch, dp_grid):
    m = _modelo(monkeypatch, dp_grid)
    base = _coste_red(m)
    m.Pflex[0, 0].set_value(1.0)          # 1 MW durante 1 h en la hora 0
    delta = _coste_red(m) - base
    esperado = PI_FLEX + PRICE[0] * (1.0 + dp_grid)   # pago − ahorro de pérdidas (1 + dp_grid < 0)
    assert delta == pytest.approx(esperado, abs=1e-9)
    if dp_grid == -1.0:
        assert delta == pytest.approx(PI_FLEX)          # sin pérdidas: solo el pago


def test_desplazamiento_ve_neutro_en_energia(monkeypatch):
    m = _modelo(monkeypatch, -1.0, flex=False, shift=True)
    base = _coste_red(m)
    m.Pdn[0, 0].set_value(1.0)            # retrasa 1 MWh de la hora 0 ...
    m.Pup[0, 1].set_value(1.0)            # ... a la hora 1, misma noche
    delta = _coste_red(m) - base
    assert delta == pytest.approx(PI_SHIFT)   # solo el pago al agregador: la energía es del cliente
