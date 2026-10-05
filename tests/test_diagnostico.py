"""Diagnóstico de escenarios (fase 7): detecta sobrecargas, tensiones, flujo inverso y tomas."""

import pytest

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.diagnostico import diagnose, mv_buses
from bess_research.network import build_network


def escenario(nombre):
    return load_scenario(PROJECT_ROOT / "config" / "scenarios" / f"{nombre}.yaml")


def test_solo_se_evaluan_nudos_de_mt():
    net = build_network(escenario("escenario_1_base"))
    mv = mv_buses(net)
    assert 0 not in mv                       # nudo de 110 kV (red externa)
    assert (net.bus.vn_kv[mv] == 20.0).all()


def test_escenario_base_sin_problemas(tmp_path):
    r = diagnose(escenario("escenario_1_base"), tmp_path)
    assert len(r["horas"]) == 24 and r["horas"].convergido.all()
    assert r["resumen"].empty, r["resumen"].to_string()
    for nombre in ("horas", "nudos", "lineas", "trafos", "resumen"):
        assert (tmp_path / f"{nombre}.csv").exists()


def test_2030_detecta_la_sobrecarga_del_trafo():
    s = diagnose(escenario("escenario_2_2030"))["resumen"]
    fila = s[(s.tipo == "trafo") & (s.problema == "sobrecarga")]
    assert list(fila.elemento) == [0]
    assert fila.n_horas.iloc[0] == 3
    assert fila.valor_peor.iloc[0] == pytest.approx(106.6, abs=0.1)
