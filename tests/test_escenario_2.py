"""Escenario 2: nueva FV y cargas de VE construidas desde el escenario."""

import copy

import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.network import build_network, build_profiles, network_at, run_ac

SC = {y: PROJECT_ROOT / "config" / "scenarios" / f"escenario_2_{y}.yaml" for y in (2030, 2050)}
EV_TYPES = ("ve_hogar_libre", "ve_hogar_valle", "ve_hogar_gestionada", "ve_trabajo")


@pytest.fixture(params=[2030, 2050])
def scenario(request):
    return copy.deepcopy(load_scenario(SC[request.param]))


def _energia(net, prof, cats, dt):
    loads = net.load[net.load.categoria.isin(cats)]
    return sum(loads.p_ref_mw[loads.categoria == c].sum() * prof[f"load_{c}"].sum() * dt for c in cats)


def test_nueva_fv_suma_lo_pedido(scenario):
    net = build_network(scenario)
    nueva = net.sgen[net.sgen.name.str.startswith("PV_nueva_")]
    assert nueva.p_peak_mw.sum() == pytest.approx(scenario["pv"]["new_total_mw"])
    assert (nueva["type"] == "PV").all()


def test_energia_de_ve_y_reparto(scenario):
    net, prof = build_network(scenario), build_profiles(scenario)
    dt, ev = scenario["time"]["timestep_hours"], scenario["ev"]
    e_res = _energia(net, prof, ["residencial"], dt)
    e_ev = _energia(net, prof, EV_TYPES, dt)
    assert e_ev == pytest.approx(ev["energy_share_residential"] * e_res, rel=1e-6)
    for t, f in ev["split"].items():
        assert _energia(net, prof, [t], dt) == pytest.approx(f * e_ev, rel=1e-6)


def test_cada_recarga_en_los_nudos_de_su_categoria(scenario):
    net = build_network(scenario)

    def buses(cat):
        return set(net.load.bus[net.load.categoria == cat])

    assert buses("ve_trabajo") <= buses("comercial_industrial")
    assert buses("ve_hogar_libre") <= buses("residencial")


def test_la_punta_converge(scenario):
    net, prof = build_network(scenario), build_profiles(scenario)
    n = network_at(net, prof, 20)
    run_ac(n)
    assert n.converged


@pytest.mark.parametrize("cambio, mensaje", [
    (lambda sc: sc["ev"]["split"].update(ve_trabajo=0.5), "debe sumar 1"),
    (lambda sc: sc["profiles"].update(load="profiles/perfil_base.csv"), "no tiene columna en el perfil"),
    (lambda sc: sc["pv"].update(new_total_mw=-1), "new_total_mw debe ser >= 0"),
])
def test_configuracion_erronea(cambio, mensaje):
    sc = copy.deepcopy(load_scenario(SC[2030]))
    cambio(sc)
    with pytest.raises(ValueError, match=mensaje):
        build_network(sc)
