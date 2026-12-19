"""Carga de escenarios: valores por defecto + escenario, fusión profunda y errores claros."""

import pytest
import yaml

from bess_research.config import (DEFAULTS_PATH, PROJECT_ROOT, ScenarioConfigError, deep_merge,
                                  load_config, load_scenario)

DEMO = PROJECT_ROOT / "config" / "scenarios" / "demo_cigre_mv.yaml"

MINIMAL = {
    "scenario": {"name": "prueba"},
    "network": {"folder": "networks/cigre_mv"},
    "time": {"date": "2026-06-21"},
    "site": {"latitude": 43.26, "longitude": -2.93, "altitude_m": 20},
    "profiles": {"load": "profiles/perfil_base.csv",
                 "price": "profiles/precio_ejemplo_24h.csv"},
    "battery": {"candidate_buses": [10]},
}


def _write(tmp_path, data, name="escenario.yaml"):
    path = tmp_path / name
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def test_deep_merge_keeps_sibling_keys_and_replaces_lists():
    base = {"battery": {"p_max_mw": 5.0, "e_max_mwh": 20.0}, "lst": [1, 2, 3]}
    out = deep_merge(base, {"battery": {"p_max_mw": 2.0}, "lst": [9]})
    assert out == {"battery": {"p_max_mw": 2.0, "e_max_mwh": 20.0}, "lst": [9]}
    assert base["battery"]["p_max_mw"] == 5.0           # no modifica la entrada


def test_minimal_scenario_inherits_defaults(tmp_path):
    sc = load_scenario(_write(tmp_path, MINIMAL))
    from bess_research.config import apply_price_index
    defaults = load_config(DEFAULTS_PATH)
    assert sc["costs"] == apply_price_index(load_config(DEFAULTS_PATH))["costs"]
    assert sc["battery"]["candidate_buses"] == [10]
    assert sc["battery"]["soc_min"] == defaults["battery"]["soc_min"]
    assert sc["time"]["timestep_hours"] == defaults["time"]["timestep_hours"]


def test_override_changes_only_that_value(tmp_path):
    data = {**MINIMAL, "battery": {"candidate_buses": [10], "p_max_mw": 2.0}}
    sc = load_scenario(_write(tmp_path, data))
    defaults = load_config(DEFAULTS_PATH)
    assert sc["battery"]["p_max_mw"] == 2.0
    assert sc["battery"]["e_max_mwh"] == defaults["battery"]["e_max_mwh"]


def test_typo_in_override_is_rejected_with_suggestion(tmp_path):
    data = {**MINIMAL, "battery": {"candidate_buses": [10], "p_max_mv": 2.0}}
    with pytest.raises(ScenarioConfigError, match=r"battery\.p_max_mv.*p_max_mw"):
        load_scenario(_write(tmp_path, data))


def test_unknown_section_is_rejected(tmp_path):
    with pytest.raises(ScenarioConfigError, match="clave desconocida 'cost'"):
        load_scenario(_write(tmp_path, {**MINIMAL, "cost": {"lifetime_years": 20}}))


def test_section_replaced_by_scalar_is_rejected(tmp_path):
    with pytest.raises(ScenarioConfigError, match="'limits' debe ser una sección"):
        load_scenario(_write(tmp_path, {**MINIMAL, "limits": 0.95}))


def test_missing_required_key_is_reported(tmp_path):
    data = {k: v for k, v in MINIMAL.items() if k != "battery"}
    with pytest.raises(ScenarioConfigError, match=r"battery\.candidate_buses"):
        load_scenario(_write(tmp_path, data))


def test_demo_scenario_only_has_case_specific_keys():
    """El escenario demo no debe repetir parámetros comunes de defaults.yaml."""
    raw = load_config(DEMO)
    defaults = load_config(DEFAULTS_PATH)
    for section, values in raw.items():
        if section in defaults and isinstance(values, dict):
            repeated = {k for k in set(values) & set(defaults[section]) if values[k] == defaults[section][k]}
            assert not repeated, f"{section} repite {repeated}"
