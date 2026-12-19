"""B12 / R1-4 (revisión EPSR): tabla de convergencia de la re-linealización.

Uso (desde la raíz del repo):

    python scripts/revision/b12_convergencia.py

Lee todos los results/<año>/**/iterations.csv (anuales; excluye archivo/, dia/ y demo) y su
summary.json, y escribe results/revision/B12/convergencia.csv (+ .json con commit y fecha).

Por caso: iteraciones, iteración elegida, error lineal máximo (pu), holgura lineal (%·h),
carga AC máxima y violaciones AC de la iteración elegida, y dos marcas:
  - factible_ac: 0 violaciones AC y holgura lineal 0 en la iteración elegida;
  - oscila: el objetivo y las violaciones alternan con periodo 2 en las 4 últimas iteraciones.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path

import pandas as pd

R = Path("results")
EXCLUIR = ("archivo", "dia", "demo_cigre_mv", "revision", "comparacion")


def commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "desconocido"


def oscila(it: pd.DataFrame) -> bool:
    if len(it) < 4:
        return False
    v = it.ac_violations.to_numpy()[-4:]
    o = it.objective_eur.to_numpy()[-4:]
    return bool(v[0] == v[2] and v[1] == v[3] and v[0] != v[1]
                and abs(o[0] - o[2]) < 1e-6 * abs(o[0]) + 1 and abs(o[1] - o[3]) < 1e-6 * abs(o[1]) + 1)


def main() -> None:
    filas = []
    for f in sorted(R.glob("20*/**/iterations.csv")):
        if any(p in f.parts for p in EXCLUIR):
            continue
        it = pd.read_csv(f)
        s = json.loads((f.parent / "summary.json").read_text())
        best = int(s.get("best_iteration") or len(it))
        b = it[it.iteration == best].iloc[0]
        filas.append(dict(
            caso=str(f.parent.relative_to(R)),
            iteraciones=len(it), elegida=best,
            fases="".join(sorted(set(it.phase.astype(str)))),
            err_lineal_max_pu=round(float(it.max_linear_error_pu.max()), 4),
            err_lineal_elegida_pu=round(float(b.max_linear_error_pu), 4),
            holgura_lineal_pct_h=round(float(b.linear_loading_slack_pct_h), 2),
            carga_ac_max_pct=round(float(b.ac_max_loading_pct), 2),
            violaciones_ac=int(b.ac_violations),
            factible_ac=bool(int(b.ac_violations) == 0 and float(b.linear_loading_slack_pct_h) == 0.0),
            oscila=oscila(it),
            sitios=str(b.sites),
        ))
    t = pd.DataFrame(filas)
    out = R / "revision" / "B12"
    out.mkdir(parents=True, exist_ok=True)
    t.to_csv(out / "convergencia.csv", index=False)
    ok = t[t.factible_ac]
    resumen = dict(
        commit=commit(), fecha=datetime.now().isoformat(timespec="seconds"), casos=len(t),
        factibles_ac=int(t.factible_ac.sum()),
        iteraciones_max_factibles=int(ok.iteraciones.max()) if len(ok) else None,
        err_lineal_max_factibles_pu=float(ok.err_lineal_max_pu.max()) if len(ok) else None,
        no_factibles=t.loc[~t.factible_ac, "caso"].tolist(),
        oscilan=t.loc[t.oscila, "caso"].tolist(),
    )
    (out / "convergencia.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False))
    pd.set_option("display.width", 250)
    print(t.drop(columns=["sitios"]).to_string(index=False))
    print("\n" + json.dumps(resumen, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
