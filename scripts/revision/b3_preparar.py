"""B3 (revisión EPSR): escenarios de la red repartida para repetir las Tablas 2–4 con `comparacion`.

Uso (raíz del repo):
    python scripts/revision/b3_preparar.py fase1   # base_2025_rep y sin_actuar_<año>_anual_rep
    #   repotenciacion de sin_actuar_<año>_anual_rep → networks/<año>/cigre_mv_<año>_rep_refuerzo
    python scripts/revision/b3_preparar.py fase2   # redes de solo trafos y el resto de YAML
Los nombres siguen las plantillas de comparacion/datos.py con año = "<año>_anual_rep".
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pandas as pd

CFG = Path("config/scenarios")
REP = "networks/cigre_mv_repartida"
NOTA = "# B3: red CIGRE MV con el alimentador 2 cargado (α12 = 0,254; results/revision/B3/calibracion.json)."
SOLVER = "solver:\n  compare_gurobi: false\n"


def escribir(f: Path, hereda: str, nombre: str, red: str, extra: str = "") -> None:
    f.write_text(f"{NOTA}\nhereda: {hereda}\nscenario:\n  name: {nombre}\nnetwork:\n  folder: {red}\n{extra}",
                 encoding="utf-8")
    print(f)


def red_refuerzo(a: str) -> str:
    return f"networks/{a}/cigre_mv_{a}_rep_refuerzo"


def red_trafos(a: str) -> str:
    return f"networks/{a}/cigre_mv_{a}_rep_solo_trafos"


def leer(f: Path) -> pd.DataFrame:
    df = pd.read_csv(f)
    return df.set_index(df.columns[0]) if df.columns[0] == "index" or df.columns[0].startswith("Unnamed") else df


def fase1() -> None:
    escribir(CFG / "2025" / "base_2025_rep.yaml", "base_2025", "base_2025_rep", REP)
    for a in ("2030", "2050"):
        escribir(CFG / a / "sensibilidades" / f"sin_actuar_{a}_anual_rep.yaml", f"sin_actuar_{a}_anual",
                 f"sin_actuar_{a}_anual_rep", REP)


def fase2() -> None:
    for a in ("2030", "2050"):
        refz = Path(red_refuerzo(a))
        assert (refz / "trafo.csv").exists(), f"falta la repotenciación de {a}: {refz}"
        out = Path(red_trafos(a))
        if out.exists():
            shutil.rmtree(out)
        shutil.copytree(REP, out)
        shutil.copy(refz / "trafo.csv", out / "trafo.csv")   # solo los trafos reforzados; líneas como sin actuar
        print("red", out, leer(out / "trafo.csv")[["name", "sn_mva"]].to_dict("records"))
        s = CFG / a / "sensibilidades"
        escribir(s / f"refuerzo_{a}_anual_rep.yaml", f"refuerzo_{a}_anual", f"refuerzo_{a}_anual_rep", red_refuerzo(a))
    s = CFG / "2030" / "sensibilidades"
    escribir(s / "baterias_plano_2030_anual_rep.yaml", "baterias_plano_2030_anual", "baterias_plano_2030_anual_rep", REP, SOLVER)
    escribir(s / "baterias_2030_anual_rep.yaml", "baterias_2030_anual", "baterias_2030_anual_rep", REP, SOLVER)
    escribir(s / "baterias_hibrido_2030_anual_rep.yaml", "baterias_hibrido_2030_anual", "baterias_hibrido_2030_anual_rep",
             red_trafos("2030"), SOLVER)
    escribir(CFG / "2050" / "sensibilidades" / "flex_hibrido_2050_anual_rep_p25.yaml", "flex_hibrido_2050_anual_p25",
             "flex_hibrido_2050_anual_rep_p25", red_trafos("2050"), SOLVER)


if __name__ == "__main__":
    {"fase1": fase1, "fase2": fase2}[sys.argv[1]]()
