"""B7(a) (revisión EPSR): días representativos (8, 12 y 24, k-medoids) frente al año completo.

Pasos (raíz del repo):

    python scripts/revision/b7a_dias_rep.py yamls        # 1. crea los 6 YAML *_rd{k}
    #   lanzar project_bess con cada uno (lote)
    python scripts/revision/b7a_dias_rep.py comprobar    # 2. YAML *_rd{k}_anual (2030): diseño fijo, 8760 h
    #   lanzar project_bess con cada uno (lote)
    python scripts/revision/b7a_dias_rep.py comparar     # 3. tabla en results/revision/B7/dias_rep.csv

Casos: baterias_plano_2030_anual (el tamaño de batería decide) y flex_hibrido_2050_anual_p25
(la flexibilidad no tiene tamaño: se compara coste y MWh/año de reducción).
Métricas: error del objetivo con días representativos frente al anual; en 2030, además, el
plan de días representativos comprobado en 8760 h (violaciones AC, holgura lineal, sobrecoste).
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

R = Path("results")
CFG = Path("config/scenarios")
KS = (8, 12, 24)
CASOS = {"2030": "baterias_plano_2030_anual", "2050": "flex_hibrido_2050_anual_p25"}


def commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "desconocido"


def carpeta(nombre: str) -> Path | None:
    hits = [p.parent for p in R.glob(f"20*/**/{nombre}/summary.json")]
    return hits[0] if hits else None


def resumen(nombre: str) -> dict | None:
    d = carpeta(nombre)
    if d is None:
        return None
    s = json.loads((d / "summary.json").read_text())
    it = pd.read_csv(d / "iterations.csv")
    b = it[it.iteration == int(s.get("best_iteration") or len(it))].iloc[0]
    out = dict(objetivo_eur=float(b.objective_eur), violaciones_ac=int(b.ac_violations),
               holgura_pct_h=float(b.linear_loading_slack_pct_h), carga_ac_max=float(b.ac_max_loading_pct),
               iteraciones=len(it), diseno=[{k: x[k] for k in ("bus", "p_n_mw", "e_n_mwh")}
                                            for x in s["installed"] if x.get("installed", 1)])
    op = pd.read_parquet(d / "bess_operation.parquet")
    if "p_flex_mw" in op:
        pr = pd.read_parquet(d / "profiles.parquet")
        w = pr["weight"] if "weight" in pr else pd.Series(1.0, index=pr.index)
        f = op.groupby("time").p_flex_mw.sum()
        out["flex_mwh_anio"] = float((f.reindex(w.index).fillna(0.0) * w).sum())
    return out


def yamls() -> None:
    for anio, base in CASOS.items():
        for k in KS:
            f = CFG / anio / "sensibilidades" / f"{base}_rd{k}.yaml"
            f.write_text(f"# B7(a): {base} con {k} días representativos (k-medoids, semilla 0).\n"
                         f"hereda: {base}\nscenario:\n  name: {base}_rd{k}\n"
                         f"time:\n  representative_days: {k}\n  representative_seed: 0\n"
                         f"solver:\n  compare_gurobi: false\n", encoding="utf-8")
            print(f)


def comprobar() -> None:
    base = CASOS["2030"]
    for k in KS:
        r = resumen(f"{base}_rd{k}")
        if r is None:
            print(f"falta {base}_rd{k}: no se crea su comprobación"); continue
        dis = "\n".join(f"    - {{bus: {d['bus']}, p_n_mw: {d['p_n_mw']}, e_n_mwh: {d['e_n_mwh']}}}"
                        for d in r["diseno"]) or "    []"
        f = CFG / "2030" / "sensibilidades" / f"{base}_rd{k}_anual.yaml"
        f.write_text(f"# B7(a): diseño de {base}_rd{k} comprobado en el año completo (8760 h).\n"
                     f"hereda: {base}\nscenario:\n  name: {base}_rd{k}_anual\n"
                     f"battery:\n  fixed_design:\n{dis}\nsolver:\n  compare_gurobi: false\n", encoding="utf-8")
        print(f, r["diseno"])


def comparar() -> None:
    filas = []
    for anio, base in CASOS.items():
        ref = resumen(base)
        if ref is None:
            raise SystemExit(f"falta el caso anual {base}")
        filas.append(dict(anio=anio, caso=base, k="8760 h", **{x: ref[x] for x in ref if x != "diseno"},
                          diseno=str(ref["diseno"]), error_objetivo_pct=0.0))
        for k in KS:
            r = resumen(f"{base}_rd{k}")
            if r is None:
                continue
            fila = dict(anio=anio, caso=f"{base}_rd{k}", k=k, **{x: r[x] for x in r if x != "diseno"},
                        diseno=str(r["diseno"]),
                        error_objetivo_pct=round(100 * (r["objetivo_eur"] - ref["objetivo_eur"]) / ref["objetivo_eur"], 3))
            if "flex_mwh_anio" in r and "flex_mwh_anio" in ref:
                fila["error_flex_pct"] = round(100 * (r["flex_mwh_anio"] - ref["flex_mwh_anio"]) / ref["flex_mwh_anio"], 2)
            c = resumen(f"{base}_rd{k}_anual")
            if c is not None:
                fila.update(anual_violaciones_ac=c["violaciones_ac"], anual_holgura_pct_h=round(c["holgura_pct_h"], 2),
                            anual_carga_ac_max=round(c["carga_ac_max"], 2),
                            anual_sobrecoste_pct=round(100 * (c["objetivo_eur"] - ref["objetivo_eur"]) / ref["objetivo_eur"], 3))
            filas.append(fila)
    t = pd.DataFrame(filas)
    out = R / "revision" / "B7"
    out.mkdir(parents=True, exist_ok=True)
    t.to_csv(out / "dias_rep.csv", index=False)
    (out / "dias_rep.json").write_text(json.dumps(dict(commit=commit(), fecha=datetime.now().isoformat(timespec="seconds"),
                                                       semilla=0, k=list(KS)), indent=2))
    pd.set_option("display.width", 250)
    print(t.drop(columns=["diseno"]).to_string(index=False))
    print(t[["caso", "diseno"]].to_string(index=False))


if __name__ == "__main__":
    {"yamls": yamls, "comprobar": comprobar, "comparar": comparar}[sys.argv[1]]()
