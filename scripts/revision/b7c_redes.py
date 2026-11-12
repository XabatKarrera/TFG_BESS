"""B7(c): redes con refuerzo parcial (subconjuntos) y sus YAML de diagnóstico.

Uso (raíz del repo):  python scripts/revision/b7c_redes.py
Crea networks/<año>/b7c/<slug>/ (copia de la red sin actuar con las filas de line.csv/trafo.csv
de los elementos del subconjunto tomadas de la red reforzada completa) y
config/scenarios/<año>/sensibilidades/b7c_<año>_<slug>.yaml (hereda sin_actuar_<año>_anual).
Después: lanzar diagnostico con cada YAML y comparar pérdidas.

Redes de control (deben reproducir pérdidas ya conocidas): 2030 {T0-1} = 554,97 MWh,
2030 completo = 370,05 MWh, 2050 completo = 767,78 MWh.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd

from bess_research.config import load_scenario

CFG = Path("config/scenarios")
SUB = {
    "2030": [("Trafo 0-1",), ("Line 1-2", "Trafo 0-1"),
             ("Line 1-2", "Line 2-3", "Trafo 0-1")],
    "2050": [("Trafo 0-1", "Trafo 0-12"),
             ("Line 1-2", "Trafo 0-1", "Trafo 0-12"), ("Line 2-3", "Trafo 0-1", "Trafo 0-12"),
             ("Line 3-8", "Trafo 0-1", "Trafo 0-12"), ("Line 1-2", "Line 2-3", "Trafo 0-1", "Trafo 0-12"),
             ("Line 1-2", "Line 3-8", "Trafo 0-1", "Trafo 0-12"), ("Line 2-3", "Line 3-8", "Trafo 0-1", "Trafo 0-12"),
             ("Line 1-2", "Line 2-3", "Line 3-8", "Trafo 0-1", "Trafo 0-12")],
}


def yaml_de(nombre: str) -> Path:
    return sorted(CFG.rglob(f"{nombre}.yaml"))[0]


def slug(s) -> str:
    return "_".join(x.replace("Line ", "L").replace("Trafo ", "T").replace("-", "") for x in s)


def leer(f: Path) -> tuple[pd.DataFrame, bool]:
    df = pd.read_csv(f)
    con_indice = df.columns[0].startswith("Unnamed") or df.columns[0] == "index"
    if con_indice:
        df = df.set_index(df.columns[0])
    return df, con_indice


def main() -> None:
    for anio, subs in SUB.items():
        sc0 = load_scenario(yaml_de(f"sin_actuar_{anio}_anual"))
        scr = load_scenario(yaml_de(f"refuerzo_{anio}_anual"))
        orig, refz = Path(sc0["network"]["folder"]), Path(scr["network"]["folder"])
        acts = pd.read_csv(Path("results") / anio / f"sin_actuar_{anio}_anual" / "repotenciacion" / "acciones.csv")
        for S in subs:
            out = Path("networks") / anio / "b7c" / slug(S)
            if out.exists():
                shutil.rmtree(out)
            shutil.copytree(orig, out)
            for fich, tipo in (("line.csv", "línea"), ("trafo.csv", "trafo")):
                idx = [int(a.elemento) for a in acts.itertuples() if a.nombre in S and str(a.tipo).startswith(tipo[:4])]
                if not idx:
                    continue
                df, ci = leer(orig / fich)
                rf, _ = leer(refz / fich)
                pos = (lambda d: d.loc) if ci else (lambda d: d.iloc)
                for i in idx:
                    assert not pos(df)[i].equals(pos(rf)[i]), f"{anio} {fich} fila {i}: la red reforzada no cambia"
                    pos(df)[i] = pos(rf)[i]
                df.to_csv(out / fich, index=ci)
            nombre = f"b7c_{anio}_{slug(S)}"
            f = CFG / anio / "sensibilidades" / f"{nombre}.yaml"
            f.write_text(f"# B7(c): {anio} con refuerzo parcial de {', '.join(S)} (sin baterías ni flexibilidad).\n"
                         f"hereda: sin_actuar_{anio}_anual\nscenario:\n  name: {nombre}\n"
                         f"network:\n  folder: {out.as_posix()}\n", encoding="utf-8")
            print(f, "→", out)


if __name__ == "__main__":
    main()
