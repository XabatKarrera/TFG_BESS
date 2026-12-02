"""B10: bomba de calor residencial (heat_pump)."""
import copy

import pytest

from bess_research.config import load_scenario
from bess_research.network import build_network, build_profiles

ESC = "sin_actuar_2030_anual"


def _sc(share):
    sc = copy.deepcopy(load_scenario(ESC))
    if share is not None:
        sc["heat_pump"] = {"energy_share_residential": share}
    return sc


def test_sin_seccion_o_cuota_cero_no_cambia_nada():
    n0 = len(build_network(_sc(None)).load)
    assert len(build_network(_sc(0.0)).load) == n0
    assert "load_bomba_calor" not in build_profiles(_sc(0.0)).columns


def test_energia_de_la_bomba_de_calor_es_la_cuota_de_la_residencial():
    sc = _sc(0.3)
    net, prof = build_network(sc), build_profiles(sc)
    dt = sc["time"]["timestep_hours"]
    cats = net.load.categoria.astype(str).str.strip()
    hp = net.load[cats == "bomba_calor"]
    assert len(hp) > 0 and (hp.q_ref_mvar == 0).all()
    e_res = net.load.p_ref_mw[cats == "residencial"].sum() * prof["load_residencial"].sum() * dt
    e_hp = hp.p_ref_mw.sum() * prof["load_bomba_calor"].sum() * dt
    assert e_hp == pytest.approx(0.3 * e_res, rel=1e-9)
    assert prof["load_bomba_calor"].max() == pytest.approx(1.0)


def test_cuota_negativa_falla():
    with pytest.raises(ValueError):
        build_network(_sc(-0.1))
