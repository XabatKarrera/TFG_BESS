"""Todos los escenarios de config/scenarios (y subcarpetas) cargan y tienen un nombre único.

scenario.name decide la carpeta de resultados (results/<name>): si dos escenarios se llaman
igual, uno pisa los resultados del otro. Además debe coincidir con el nombre del fichero, para
encontrar el YAML de cada carpeta de resultados (y al revés).
"""
from collections import Counter

import pytest

from bess_research.config import SCENARIOS_DIR, load_scenario

FICHEROS = sorted(SCENARIOS_DIR.rglob("*.yaml"))


@pytest.mark.parametrize("path", FICHEROS, ids=lambda p: str(p.relative_to(SCENARIOS_DIR)))
def test_el_escenario_carga_y_su_nombre_es_el_del_fichero(path):
    assert load_scenario(path)["scenario"]["name"] == path.stem


def test_nombres_de_fichero_unicos():
    repetidos = [n for n, c in Counter(p.stem for p in FICHEROS).items() if c > 1]
    assert not repetidos, f"nombres repetidos en subcarpetas: {repetidos}"
