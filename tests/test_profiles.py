"""Perfiles desde CSV: demanda por categoría, generación no FV y precio."""

import copy

import numpy as np
import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.network import build_profiles

SCENARIO = PROJECT_ROOT / "config" / "scenarios" / "demo_cigre_mv.yaml"

# Valores que tenía el escenario antes de pasar a CSV: el cambio no debe alterarlos
OLD_LOAD = [0.55, 0.50, 0.47, 0.45, 0.45, 0.48, 0.58, 0.70, 0.78, 0.80, 0.80, 0.80,
            0.78, 0.76, 0.74, 0.74, 0.77, 0.85, 0.93, 0.98, 1.00, 0.95, 0.80, 0.65]
OLD_PRICE = [60, 55, 52, 50, 50, 55, 70, 90, 85, 70, 55, 45,
             40, 40, 45, 55, 70, 100, 140, 160, 160, 140, 110, 80]


@pytest.fixture
def scenario():
    return copy.deepcopy(load_scenario(SCENARIO))


def write_profile(path, columns: dict, hours=None):
    n = len(next(iter(columns.values())))
    hours = range(n) if hours is None else hours
    rows = [",".join([str(h), *(str(v[i]) for v in columns.values())]) for i, h in enumerate(hours)]
    path.write_text("\n".join([",".join(["hour", *columns]), *rows]) + "\n", encoding="utf-8")
    return str(path)   # ruta absoluta: PROJECT_ROOT / abs = abs


def test_demo_profiles_unchanged(scenario):
    p = build_profiles(scenario)
    assert len(p) == 24
    # Versión provisional: ambas categorías repiten la curva anterior
    assert np.allclose(p.load_residencial, OLD_LOAD)
    assert np.allclose(p.load_comercial_industrial, OLD_LOAD)
    assert np.allclose(p.price_eur_mwh, OLD_PRICE)


def test_one_column_per_category(scenario, tmp_path):
    scenario["profiles"]["load"] = write_profile(
        tmp_path / "c.csv", {"residencial": [0.3] * 24, "industrial": [0.9] * 24})
    p = build_profiles(scenario)
    assert np.allclose(p.load_residencial, 0.3)
    assert np.allclose(p.load_industrial, 0.9)


def test_negative_price_allowed(scenario, tmp_path):
    scenario["profiles"]["price"] = write_profile(tmp_path / "p.csv", {"price_eur_mwh": [-5.0] * 24})
    assert (build_profiles(scenario).price_eur_mwh == -5.0).all()


@pytest.mark.parametrize(
    "columns, hours, message",
    [
        ({"residencial": [0.5] * 23}, None, "tiene 23 filas y el escenario necesita 24"),
        ({"residencial": [0.5] * 25}, None, "tiene 25 filas"),
        ({"residencial": [0.5] * 24}, list(range(1, 25)), "la columna 'hour' debe ser"),
        ({"residencial": [0.5] * 23 + [-0.1]}, None, "debe ser >= 0.0; falla en las horas \\[23\\]"),
        ({"residencial": [0.5] * 23 + [""]}, None, "valores vacíos o no numéricos .* \\[23\\]"),
        ({"residencial": [0.5] * 24, "comercial": [0.5] * 23 + [-1]}, None, "'comercial' debe ser >= 0.0"),
    ],
)
def test_invalid_load_profile_is_rejected(scenario, tmp_path, columns, hours, message):
    scenario["profiles"]["load"] = write_profile(tmp_path / "mal.csv", columns, hours)
    with pytest.raises(ValueError, match=message):
        build_profiles(scenario)


def test_load_file_without_profiles(scenario, tmp_path):
    f = tmp_path / "solo_hora.csv"
    f.write_text("hour\n" + "\n".join(map(str, range(24))) + "\n", encoding="utf-8")
    scenario["profiles"]["load"] = str(f)
    with pytest.raises(ValueError, match="solo tiene la columna 'hour'"):
        build_profiles(scenario)


def test_generation_profile(scenario, tmp_path):
    scenario["profiles"]["generation"] = write_profile(tmp_path / "g.csv", {"CHP": [0.8] * 24})
    assert np.allclose(build_profiles(scenario).sgen_CHP, 0.8)


def test_pv_column_in_generation_is_rejected(scenario, tmp_path):
    scenario["profiles"]["generation"] = write_profile(tmp_path / "g.csv", {"PV": [0.5] * 24})
    with pytest.raises(ValueError, match="la FV se calcula con pvlib"):
        build_profiles(scenario)


def test_missing_file(scenario):
    scenario["profiles"]["price"] = "profiles/no_existe.csv"
    with pytest.raises(FileNotFoundError, match="no_existe.csv"):
        build_profiles(scenario)


def test_missing_profiles_block(scenario):
    del scenario["profiles"]
    with pytest.raises(ValueError, match="profiles.load"):
        build_profiles(scenario)
