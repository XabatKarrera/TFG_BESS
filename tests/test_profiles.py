"""Perfiles de demanda y precio desde CSV: lectura correcta y errores claros."""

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


def write_profile(path, column, values, hours=None):
    hours = range(len(values)) if hours is None else hours
    lines = [f"hour,{column}"] + [f"{h},{v}" for h, v in zip(hours, values)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)   # ruta absoluta: PROJECT_ROOT / abs = abs


def test_demo_profiles_unchanged(scenario):
    p = build_profiles(scenario)
    assert len(p) == 24
    assert np.allclose(p.load_factor, OLD_LOAD)
    assert np.allclose(p.price_eur_mwh, OLD_PRICE)


def test_custom_profile_is_used(scenario, tmp_path):
    scenario["profiles"]["load"] = write_profile(tmp_path / "plano.csv", "load_factor", [0.7] * 24)
    assert np.allclose(build_profiles(scenario).load_factor, 0.7)


def test_negative_price_allowed(scenario, tmp_path):
    scenario["profiles"]["price"] = write_profile(tmp_path / "p.csv", "price_eur_mwh", [-5.0] * 24)
    assert (build_profiles(scenario).price_eur_mwh == -5.0).all()


@pytest.mark.parametrize(
    "column, values, hours, message",
    [
        ("load_factor", [0.5] * 23, None, "tiene 23 filas y el escenario necesita 24"),
        ("load_factor", [0.5] * 25, None, "tiene 25 filas"),
        ("load_factor", [0.5] * 24, list(range(1, 25)), "la columna 'hour' debe ser"),
        ("load_factor", [0.5] * 23 + [-0.1], None, "debe ser >= 0.0; falla en las horas \\[23\\]"),
        ("load_factor", [0.5] * 23 + [""], None, "valores vacíos o no numéricos .* \\[23\\]"),
        ("carga", [0.5] * 24, None, "falta la columna 'load_factor'"),
    ],
)
def test_invalid_load_profile_is_rejected(scenario, tmp_path, column, values, hours, message):
    scenario["profiles"]["load"] = write_profile(tmp_path / "mal.csv", column, values, hours)
    with pytest.raises(ValueError, match=message):
        build_profiles(scenario)


def test_missing_file(scenario):
    scenario["profiles"]["price"] = "profiles/no_existe.csv"
    with pytest.raises(FileNotFoundError, match="no_existe.csv"):
        build_profiles(scenario)


def test_missing_profiles_block(scenario):
    del scenario["profiles"]
    with pytest.raises(ValueError, match="profiles.load"):
        build_profiles(scenario)
