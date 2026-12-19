"""Revisión B8/IPC: índice de precios de la red (reinforcement.price_index)."""
import copy

import pytest

from bess_research.config import (DEFAULTS_PATH, PRICE_INDEX_APPLIED, PRICE_INDEXED_KEYS, apply_price_index,
                                  load_config, load_scenario)
from bess_research.costes import load_cable_catalog, trafo_cost

F = 1.281


def _raw(f=None):
    cfg = load_config(DEFAULTS_PATH)
    if f is not None:
        cfg["reinforcement"]["price_index"] = f
    return cfg


def test_defaults_declara_indice():
    assert _raw()["reinforcement"]["price_index"] == pytest.approx(F)


def test_indice_1_no_cambia_nada():
    raw = _raw(1.0)
    out = apply_price_index(copy.deepcopy(raw))
    for sec, keys in PRICE_INDEXED_KEYS.items():
        for k in keys:
            assert out[sec][k] == raw[sec][k]
    out["reinforcement"].pop(PRICE_INDEX_APPLIED)
    assert out == raw


def test_indice_escala_solo_costes_iet():
    raw = _raw(F)
    out = apply_price_index(copy.deepcopy(raw))
    for sec, keys in PRICE_INDEXED_KEYS.items():
        for k in keys:
            assert out[sec][k] == pytest.approx(raw[sec][k] * F, rel=1e-12)
    for k in ("capex_energy_eur_per_mwh", "capex_power_eur_per_mw", "lifetime_years", "discount_rate"):
        assert out["costs"][k] == raw["costs"][k]
    for k in ("lifetime_years", "trafo_sizes_mva", "cable_catalog"):
        assert out["reinforcement"][k] == raw["reinforcement"][k]


def test_no_se_aplica_dos_veces():
    once = apply_price_index(_raw(F))
    twice = apply_price_index(copy.deepcopy(once))
    assert twice == once


def test_load_scenario_aplica_indice():
    raw = _raw()
    sc = load_scenario("sin_actuar_2030_anual")
    f = raw["reinforcement"]["price_index"]
    assert sc["reinforcement"][PRICE_INDEX_APPLIED] is True
    assert sc["costs"]["capex_fixed_eur_per_site"] == pytest.approx(raw["costs"]["capex_fixed_eur_per_site"] * f)
    assert sc["reinforcement"]["position_mv_eur"] == pytest.approx(raw["reinforcement"]["position_mv_eur"] * f)
    t = trafo_cost(40, sc["reinforcement"], new_position=True)
    t0 = trafo_cost(40, raw["reinforcement"], new_position=True)
    assert t["capex_eur"] == pytest.approx(t0["capex_eur"] * f)
    assert t["om_eur_year"] == pytest.approx(t0["om_eur_year"] * f)


def test_catalogo_cables_escala_precios_y_no_electricos():
    reinf = _raw()["reinforcement"]
    c1 = load_cable_catalog(reinforcement={**reinf, "price_index": 1.0})
    cf = load_cable_catalog(reinforcement={**reinf, "price_index": F})
    for col in ("capex_eur_per_km", "om_eur_per_km_year"):
        assert list(cf[col]) == pytest.approx(list(c1[col] * F), rel=1e-12)
    for col in ("seccion_mm2", "r_ohm_per_km", "x_ohm_per_km", "c_nf_per_km", "max_i_ka"):
        assert (cf[col] == c1[col]).all()


def test_indice_no_positivo_falla():
    with pytest.raises(ValueError):
        apply_price_index(_raw(0.0))
