"""Herencia de escenarios: clave ``hereda``."""
import shutil

import pytest

from bess_research.config import PROJECT_ROOT, ScenarioConfigError, load_scenario

DEMO = PROJECT_ROOT / "config" / "scenarios" / "demo_cigre_mv.yaml"


@pytest.fixture
def padre(tmp_path):
    p = tmp_path / "padre.yaml"
    shutil.copy(DEMO, p)
    return p


def _hijo(tmp_path, texto, nombre="hijo.yaml"):
    p = tmp_path / nombre
    p.write_text(texto, encoding="utf-8")
    return p


def test_variante_igual_al_padre_salvo_lo_que_cambia(tmp_path, padre):
    hijo = _hijo(tmp_path, "hereda: padre\nscenario:\n  name: hijo\nlimits:\n  overload_budget_pct_h: 10\n")
    esperado = load_scenario(padre)
    esperado["scenario"]["name"] = "hijo"
    esperado["limits"]["overload_budget_pct_h"] = 10
    assert load_scenario(hijo) == esperado


def test_herencia_encadenada(tmp_path, padre):
    _hijo(tmp_path, "hereda: padre\nscenario:\n  name: hijo\nlimits:\n  overload_budget_pct_h: 10\n")
    nieto = _hijo(tmp_path, "hereda: hijo\nscenario:\n  name: nieto\n", "nieto.yaml")
    sc = load_scenario(nieto)
    assert sc["scenario"]["name"] == "nieto"
    assert sc["limits"]["overload_budget_pct_h"] == 10


def test_variante_sin_nombre_propio_da_error(tmp_path, padre):
    hijo = _hijo(tmp_path, "hereda: padre\nlimits:\n  overload_budget_pct_h: 10\n")
    with pytest.raises(ScenarioConfigError, match="propio scenario.name"):
        load_scenario(hijo)


def test_padre_inexistente_da_error(tmp_path):
    hijo = _hijo(tmp_path, "hereda: no_existe_xyz\nscenario:\n  name: hijo\n")
    with pytest.raises(ScenarioConfigError, match="no se encuentra"):
        load_scenario(hijo)


def test_herencia_circular_da_error(tmp_path):
    _hijo(tmp_path, "hereda: b\nscenario:\n  name: a\n", "a.yaml")
    b = _hijo(tmp_path, "hereda: a\nscenario:\n  name: b\n", "b.yaml")
    with pytest.raises(ScenarioConfigError, match="circular"):
        load_scenario(b)


def test_clave_desconocida_en_la_variante_da_error(tmp_path, padre):
    hijo = _hijo(tmp_path, "hereda: padre\nscenario:\n  name: hijo\ninventada: 1\n")
    with pytest.raises(ScenarioConfigError):
        load_scenario(hijo)
