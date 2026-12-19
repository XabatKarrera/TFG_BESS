"""B7(b) (revisión EPSR): qué pasaría sin la validación AC.

La iteración 1 de cada caso es la solución del modelo lineal pura (linealizada alrededor del
caso sin baterías), sin ninguna corrección AC. Su validación AC (guardada en iterations.csv)
mide el error de factibilidad que tendría un planificador que se fiara del modelo lineal.

Uso (raíz del repo):  python scripts/revision/b7b_sin_ac.py
Salida: results/revision/B7/sin_ac.csv (+ .json con commit y fecha).
Solo casos cuya iteración elegida es factible en AC (los demás no tienen solución que comparar).
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path

import pandas as pd

R = Path("results")
EXCLUIR = ("archivo", "dia", "demo_cigre_mv", "revision", "comparacion")
LIMITE = 80.0


def commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "desconocido"


def main() -> None:
    filas = []
    for f in sorted(R.glob("20*/**/iterations.csv")):
        if any(p in f.parts for p in EXCLUIR):
            continue
        it = pd.read_csv(f)
        s = json.loads((f.parent / "summary.json").read_text())
        best = int(s.get("best_iteration") or len(it))
        b = it[it.iteration == best].iloc[0]
        if int(b.ac_violations) != 0 or float(b.linear_loading_slack_pct_h) != 0.0:
            continue
        i1 = it.iloc[0]
        filas.append(dict(
            caso=str(f.parent.relative_to(R)), iteraciones=len(it),
            it1_carga_ac_max_pct=round(float(i1.ac_max_loading_pct), 2),
            it1_exceso_pp=round(max(float(i1.ac_max_loading_pct) - LIMITE, 0.0), 2),
            it1_violaciones_ac=int(i1.ac_violations), it1_err_lineal_pu=round(float(i1.max_linear_error_pu), 4),
            it1_sitios=str(i1.sites), final_sitios=str(b.sites),
            cambia_diseno=str(i1.sites) != str(b.sites),
            delta_objetivo_pct=round(100 * (float(b.objective_eur) - float(i1.objective_eur)) / float(i1.objective_eur), 4),
        ))
    t = pd.DataFrame(filas)
    out = R / "revision" / "B7"
    out.mkdir(parents=True, exist_ok=True)
    t.to_csv(out / "sin_ac.csv", index=False)
    res = dict(commit=commit(), fecha=datetime.now().isoformat(timespec="seconds"), casos=len(t),
               casos_infactibles_sin_ac=int((t.it1_violaciones_ac > 0).sum()),
               exceso_max_pp=float(t.it1_exceso_pp.max()), violaciones_max=int(t.it1_violaciones_ac.max()),
               cambian_diseno=t.loc[t.cambia_diseno, "caso"].tolist())
    (out / "sin_ac.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    pd.set_option("display.width", 250)
    print(t.drop(columns=["it1_sitios", "final_sitios"]).to_string(index=False))
    print(json.dumps(res, indent=2, ensure_ascii=False))
    print(t.loc[t.cambia_diseno, ["caso", "it1_sitios", "final_sitios"]].to_string(index=False))


if __name__ == "__main__":
    main()
