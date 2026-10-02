"""Cada carga sigue el perfil de su categoría y cada sgen el de su tipo (sin FV por defecto)."""

import copy

import numpy as np
import pandapower as pp
import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.network import build_network, build_profiles, network_at

SCENARIO = PROJECT_ROOT / "config" / "scenarios" / "demo_cigre_mv.yaml"
NOON = 12


def _write(path, columns: dict):
    rows = [",".join([str(h), *(str(v[h]) for v in columns.values())]) for h in range(24)]
    path.write_text("\n".join([",".join(["hour", *columns]), *rows]) + "\n", encoding="utf-8")
    return str(path)


@pytest.fixture
def scenario(tmp_path):
    sc = copy.deepcopy(load_scenario(SCENARIO))
    sc["profiles"]["load"] = _write(tmp_path / "carga.csv",
                                    {"residencial": [0.5] * 24, "comercial_industrial": [0.9] * 24})
    return sc


def test_cada_categoria_sigue_su_perfil(scenario):
    net, prof = build_network(scenario), build_profiles(scenario)
    n = network_at(net, prof, NOON)
    res = net.load.categoria == "residencial"
    assert res.any() and (~res).any()
    assert np.allclose(n.load.p_mw[res], net.load.p_ref_mw[res] * 0.5)
    assert np.allclose(n.load.q_mvar[res], net.load.q_ref_mvar[res] * 0.5)
    assert np.allclose(n.load.p_mw[~res], net.load.p_ref_mw[~res] * 0.9)


def test_generador_no_fv_no_sigue_la_fv(scenario, tmp_path):
    scenario["profiles"]["generation"] = _write(tmp_path / "gen.csv", {"CHP": [0.8] * 24})
    net, prof = build_network(scenario), build_profiles(scenario)
    idx = pp.create_sgen(net, bus=5, p_mw=0.0, type="CHP", name="CHP_5")
    net.sgen.loc[idx, "p_peak_mw"] = 2.0
    n = network_at(net, prof, NOON)
    assert n.sgen.at[idx, "p_mw"] == pytest.approx(1.6)
    pv = net.sgen["type"] == "PV"
    assert np.allclose(n.sgen.p_mw[pv], net.sgen.p_peak_mw[pv] * prof.pv_factor.iloc[NOON])
    assert prof.pv_factor.iloc[NOON] != pytest.approx(0.8)   # la prueba distingue ambos perfiles


def test_sgen_de_tipo_sin_perfil(scenario):
    net, prof = build_network(scenario), build_profiles(scenario)
    pp.create_sgen(net, bus=5, p_mw=1.0, type="WP")
    with pytest.raises(ValueError, match="type 'WP' sin perfil"):
        network_at(net, prof, 0)


def test_sgen_sin_tipo_no_se_trata_como_fv(scenario):
    net, prof = build_network(scenario), build_profiles(scenario)
    pp.create_sgen(net, bus=5, p_mw=1.0)            # sin type: no debe tratarse como FV
    with pytest.raises(ValueError, match="type vacío"):
        network_at(net, prof, 0)


def test_carga_sin_categoria(scenario):
    net, prof = build_network(scenario), build_profiles(scenario)
    net.load.loc[0, "categoria"] = None
    with pytest.raises(ValueError, match="categoria vacío"):
        network_at(net, prof, 0)


def test_categoria_sin_perfil(scenario):
    net, prof = build_network(scenario), build_profiles(scenario)
    net.load.loc[0, "categoria"] = "hospital"
    with pytest.raises(ValueError, match="categoria 'hospital' sin perfil"):
        network_at(net, prof, 0)
