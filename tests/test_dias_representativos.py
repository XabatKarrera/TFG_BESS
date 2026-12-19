"""B7(a): días representativos y diseño fijo (parche_dias_rep)."""
from pathlib import Path

import numpy as np
import pandas as pd
from pyomo.repn import generate_standard_repn

from bess_research import dias_representativos as dr
from bess_research.config import load_scenario
from bess_research.optimization import build_model

T, C, B, R = 48, 2, 3, 2


class _Lin:
    def __init__(self, t=T):
        self.candidates = [5, 10]
        self.v0 = np.ones((t, B))
        self.dv = np.zeros((t, B, C))
        self.loading0 = np.full((t, R), 50.0)
        self.dloading = np.zeros((t, R, C))
        self.dloading_p = None
        self.p_ref = np.zeros((t, C))
        self.p_grid0 = np.ones(t)
        self.dp_grid = -np.ones((t, C))


def _sc():
    sc = load_scenario(Path("config/scenarios/2030/baterias_plano_2030_anual.yaml"))
    sc["flexibility"] = {"enabled": False}
    sc["ev_shift"] = {"enabled": False}
    sc["time"]["timestep_hours"] = 1.0
    return sc


def _perfiles(w=None):
    idx = pd.date_range("2025-01-01", periods=T, freq="h", tz="Europe/Madrid")
    p = pd.DataFrame({"price_eur_mwh": np.full(T, 50.0)}, index=idx)
    if w is not None:
        p["weight"] = w
    return p


def _coef(expr, var):
    r = generate_standard_repn(expr)
    return dict(zip([id(v) for v in r.linear_vars], r.linear_coefs)).get(id(var), 0.0)


def test_sin_pesos_no_hay_restriccion_diaria():
    m = build_model(_Lin(), _perfiles(), _sc())
    assert not hasattr(m, "e_day")


def test_pesos_en_energia_y_soc_diario():
    w = np.r_[np.full(24, 2.0), np.full(24, 1.0)]
    m = build_model(_Lin(), _perfiles(w), _sc())
    assert _coef(m.energy_cost.expr, m.Pdis[0, 0]) == -100.0   # 50 €/MWh · w=2 · dp_grid=-1
    assert _coef(m.energy_cost.expr, m.Pdis[0, 30]) == -50.0
    assert len(m.e_day) == C * 1                              # una frontera entre los 2 días


def test_diseno_fijo():
    sc = _sc()
    sc["battery"]["fixed_design"] = [{"bus": 10, "p_n_mw": 1.5, "e_n_mwh": 3.0}]
    m = build_model(_Lin(), _perfiles(), sc)
    assert m.y[1].fixed and m.y[1].value == 1 and m.Pn[1].value == 1.5 and m.En[1].value == 3.0
    assert m.y[0].fixed and m.y[0].value == 0 and m.Pn[0].value == 0.0


def test_seleccion_kmedoids_tres_tipos_de_dia():
    n = 365
    idx = pd.date_range("2025-01-01", periods=24 * n, freq="h", tz="Europe/Madrid")
    tipo = np.repeat(np.arange(n) % 3, 24)
    h = np.tile(np.arange(24), n)
    p = pd.DataFrame({"load_a": np.sin(h / 24 * np.pi * (tipo + 1)), "pv_factor": 0.1 * tipo,
                      "price_eur_mwh": 40.0 + 10 * tipo}, index=idx)
    dias, pesos = dr.seleccionar(p, 3, seed=0)
    assert pesos.sum() == n and sorted(dias % 3) == [0, 1, 2] and sorted(pesos) == [121, 122, 122]
    sc = {"time": {"representative_days": 3, "representative_seed": 0, "timestep_hours": 1.0}}
    out = dr.aplicar(p, sc)
    assert len(out) == 72 and out["weight"].sum() == 24 * n
    assert dr.aplicar(p, {"time": {"representative_days": 0}}) is p
