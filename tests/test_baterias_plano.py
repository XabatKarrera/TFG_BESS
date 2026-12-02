"""Ajuste 1 de la auditoría: baterías sin arbitraje (precio plano)."""

import numpy as np
import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.network import build_profiles

SC = PROJECT_ROOT / "config" / "scenarios"


@pytest.mark.parametrize("year", ["2030", "2050"])
def test_plano_igual_que_baterias_salvo_el_precio(year):
    a = load_scenario(SC / f"baterias_{year}.yaml")
    b = load_scenario(SC / f"baterias_plano_{year}.yaml")
    assert b["scenario"]["name"] == f"baterias_plano_{year}"
    for key in ("network", "time", "site", "demand_growth", "pv", "ev", "battery", "costs", "limits", "oltc"):
        assert a.get(key) == b.get(key), key
    assert a["profiles"]["load"] == b["profiles"]["load"]
    assert b["profiles"]["price"].endswith("precio_plano_24h.csv")


def test_precio_plano_es_la_media_del_de_ejemplo():
    a = build_profiles(load_scenario(SC / "baterias_2030.yaml")).price_eur_mwh.to_numpy()
    b = build_profiles(load_scenario(SC / "baterias_plano_2030.yaml")).price_eur_mwh.to_numpy()
    assert np.ptp(b) == 0
    assert b[0] == pytest.approx(a.mean(), abs=0.01)


def test_costes_de_la_auditoria():
    c = load_scenario(SC / "baterias_2030.yaml")["costs"]
    assert c["discount_rate"] == pytest.approx(0.0658)
    assert c["degradation_eur_per_mwh"] == 33
