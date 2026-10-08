"""Regulación automática de tomas de la subestación (cambiador en carga)."""

import copy
import shutil

import pandas as pd
import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.network import build_network, build_profiles, network_at, run_ac

SCENARIO = PROJECT_ROOT / "config" / "scenarios" / "escenario_1_base.yaml"
PEAK = 20


@pytest.fixture
def scenario():
    return copy.deepcopy(load_scenario(SCENARIO))


def test_un_regulador_por_trafo_con_oltc(scenario):
    net = build_network(scenario)
    assert len(net.controller) == int(net.trafo.oltc.sum()) > 0


def test_la_toma_lleva_la_mt_a_su_banda(scenario):
    lo, hi = scenario["oltc"]["vm_lower_pu"], scenario["oltc"]["vm_upper_pu"]
    net, prof = build_network(scenario), build_profiles(scenario)
    n = network_at(net, prof, PEAK)
    run_ac(n)
    for tid, tr in n.trafo.iterrows():
        vm = n.res_bus.at[tr.lv_bus, "vm_pu"]
        at_limit = tr.tap_pos in (tr.tap_min, tr.tap_max)
        assert at_limit or lo - 1e-3 <= vm <= hi + 1e-3, f"trafo {tid}: {vm:.3f} p.u., toma {tr.tap_pos}"


def test_regular_sube_la_tension_en_punta(scenario):
    net, prof = build_network(scenario), build_profiles(scenario)
    con = network_at(net, prof, PEAK)
    run_ac(con)
    sin = network_at(net, prof, PEAK)
    run_ac(sin, control=False)
    assert con.res_bus.vm_pu.min() > sin.res_bus.vm_pu.min()


def test_banda_mas_estrecha_que_un_escalon(scenario):
    scenario["oltc"]["vm_upper_pu"] = scenario["oltc"]["vm_lower_pu"] + 0.01   # 1 % < escalón de 1,5 %
    with pytest.raises(ValueError, match="oscilaría"):
        build_network(scenario)


def test_desactivada_no_anade_reguladores(scenario):
    scenario["oltc"]["enabled"] = False
    assert len(build_network(scenario).controller) == 0


def test_oltc_sin_datos_de_tomas(scenario, tmp_path):
    folder = tmp_path / "red"
    shutil.copytree(PROJECT_ROOT / scenario["network"]["folder"], folder)
    tr = pd.read_csv(folder / "trafo.csv", index_col="index")
    tr["tap_step_percent"] = None
    tr.to_csv(folder / "trafo.csv", index_label="index")
    scenario["network"]["folder"] = str(folder)
    with pytest.raises(ValueError, match="faltan datos del cambiador"):
        build_network(scenario)
