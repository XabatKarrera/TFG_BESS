import importlib.util
from pathlib import Path

import pandas as pd

spec = importlib.util.spec_from_file_location("b3_parcial", Path("scripts/revision/b3_parcial.py"))
b3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b3)

COLS = ["index", "name", "std_type", "max_i_ka"]


def _red(d: Path, tipo: str, ika: float) -> None:
    d.mkdir()
    pd.DataFrame([[0, "Line 1-2", "A", 0.255], [10, "Line 12-13", tipo, ika], [11, "Line 13-14", tipo, ika]],
                 columns=COLS).to_csv(d / "line.csv", index=False)
    (d / "trafo.csv").write_text("name,sn_mva\nT,50\n")


def test_solo_cambian_las_dos_lineas(tmp_path):
    _red(tmp_path / "t", "OHL", 0.195)
    _red(tmp_path / "r", "400", 0.45)
    out = b3.preparar_red(tmp_path / "t", tmp_path / "r", tmp_path / "o")
    assert out.set_index("name").loc[["Line 12-13", "Line 13-14"], "max_i_ka"].tolist() == [0.45, 0.45]
    assert out.set_index("name").loc["Line 1-2", "std_type"] == "A"
    assert (tmp_path / "o" / "trafo.csv").read_text() == "name,sn_mva\nT,50\n"


def test_yaml_solo_alimentador_1(tmp_path):
    t = b3.escribir_yaml(tmp_path / "x.yaml")
    assert "buses: [3, 4, 5, 6, 7, 8, 9, 10, 11]" in t and "13" not in t.split("flexibility:")[1]


def test_coste_lineas_suma_solo_las_dos():
    spec2 = importlib.util.spec_from_file_location("b3c", Path("scripts/revision/b3_parcial_coste.py"))
    m = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(m)
    acts = pd.DataFrame({"nombre": ["Trafo 0-1", "Line 12-13", "Line 13-14"], "capex_eur": [1e6, 2e5, 1e5],
                         "om_eur_year": [10.0, 2.0, 1.0]})
    capex, anual, om = m.coste_lineas(acts, 0.05, 10)
    crf = 0.05 / (1 - 1.05 ** -10)
    assert capex == 3e5 and om == 3.0 and abs(anual - (3e5 * crf + 3.0)) < 1e-6
