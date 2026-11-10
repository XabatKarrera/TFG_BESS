"""Memoria de project_bess: la mejor iteración no retiene el modelo Pyomo (parche_memoria)."""
import inspect

from bess_research import project_bess as pb


def test_best_no_guarda_el_modelo():
    src = inspect.getsource(pb.optimize_successive)
    assert '"m": m' not in src
    assert '"p_inj": net_injections(m)' in src
    assert 'p_ref=best["p_inj"]' in src
    assert "gc.collect()" in src


def test_main_libera_modelos_auxiliares():
    src = inspect.getsource(pb.main)
    assert 'best[k] for k in ("lin"' in src
    assert "del mg" in src and "del mb" in src
    assert 'so.get("compare_gurobi", True)' in src
