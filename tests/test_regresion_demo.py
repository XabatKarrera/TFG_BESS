"""Regresión: la demo de referencia (demo_cigre_mv) debe seguir dando el mismo resultado.

Valores fijados el 19-10-2026 (CLAUDE.md): batería solo en el nudo 10, 0,22 MW / 0,53 MWh,
Vmin 0,9330 pu con batería. Si un cambio busca modificarlos, actualizar aquí y en CLAUDE.md.
Tarda ~30 s (Gurobi): marcada como slow.
"""
import pytest

from bess_research import project_bess


@pytest.fixture(scope="module")
def resumen():
    return project_bess.main()


@pytest.mark.slow
def test_emplazamiento_y_tamano(resumen):
    instaladas = [b for b in resumen["installed"] if b["installed"]]
    assert [b["bus"] for b in instaladas] == [10]
    assert instaladas[0]["p_n_mw"] == pytest.approx(0.222, abs=0.002)
    assert instaladas[0]["e_n_mwh"] == pytest.approx(0.527, abs=0.005)


@pytest.mark.slow
def test_validacion_ac(resumen):
    ac = resumen["ac"]["con_bess"]
    assert ac["v_min_pu"] == pytest.approx(0.933, abs=5e-4)
    assert ac["voltage_violations"] == 0
    assert ac["loading_violations"] == 0
    assert resumen["ac"]["sin_bess"]["v_min_pu"] == pytest.approx(0.9295, abs=5e-4)


@pytest.mark.slow
def test_objetivo_y_coherencia(resumen):
    obj = resumen["objective_linear_model_eur_day"]
    assert obj["con_bess"] == pytest.approx(63612.4, rel=1e-3)
    assert obj["sin_bess"] == pytest.approx(64681.3, rel=1e-3)
    assert resumen["simultaneous_charge_discharge_hours"] == 0
    assert abs(resumen["energy_balance_max_soc_diff"]) < 1e-6
