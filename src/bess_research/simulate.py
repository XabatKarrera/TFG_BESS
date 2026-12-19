"""Simulación de 24 h (sin baterías ni optimización) con resultados por línea y hora.

    python -m bess_research.simulate [--scenario config/scenarios/demo_cigre_mv.yaml]

Carga la red y los perfiles del escenario, resuelve el flujo de potencia AC en cada
hora y guarda, para cada línea y transformador, la corriente o la potencia, su
límite, el porcentaje de carga y si hay sobrecarga.

Criterio de sobrecarga (configurable en ``limits.loading_max_percent``, 100 % por
defecto):

    carga_pct = I / I_max · 100        (líneas; I_max = max_i_ka · df · parallel)
    carga_pct = S / S_n · 100          (transformadores; lo calcula pandapower)
    sobrecarga  si  carga_pct > loading_max_percent

Es el mismo porcentaje que usa pandapower (``loading_percent``). En las líneas se
guarda además la corriente admisible en A y cuántos amperios sobran o faltan.
"""

from __future__ import annotations
from .config import results_dir

import argparse
from pathlib import Path

import pandas as pd
import pandapower as pp

from .config import PROJECT_ROOT, load_scenario
from .network import build_network, build_profiles, network_at, run_ac

DEFAULT_SCENARIO = PROJECT_ROOT / "config" / "scenarios" / "demo_cigre_mv.yaml"


def branch_timeseries(net: pp.pandapowerNet, profiles: pd.DataFrame,
                      loading_max_pct: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Flujo AC hora a hora sin baterías. Devuelve (líneas, transformadores) en formato largo.

    Una fila por elemento y hora. Columnas de líneas:
    hour, line, name, from_bus, to_bus, length_km, p_from_mw, q_from_mvar, i_a,
    i_max_a, loading_pct, margin_a, overload.
    ``margin_a`` = corriente admisible según el criterio − corriente; negativa si hay sobrecarga.
    """
    line_rows, trafo_rows = [], []
    # Corriente admisible efectiva de cada línea (A), igual que la usa pandapower
    i_max_a = net.line.max_i_ka * net.line.df * net.line.parallel * 1000.0
    i_lim_a = i_max_a * loading_max_pct / 100.0

    for t in range(len(profiles)):
        n = network_at(net, profiles, t)
        run_ac(n)
        rl = n.res_line
        line_rows.append(pd.DataFrame({
            "hour": t,
            "line": n.line.index,
            "name": n.line.name.to_numpy(),
            "from_bus": n.line.from_bus.to_numpy(),
            "to_bus": n.line.to_bus.to_numpy(),
            "length_km": n.line.length_km.to_numpy(),
            "p_from_mw": rl.p_from_mw.to_numpy(),
            "q_from_mvar": rl.q_from_mvar.to_numpy(),
            "i_a": rl.i_ka.to_numpy() * 1000.0,
            "i_max_a": i_max_a.to_numpy(),
            "loading_pct": rl.loading_percent.to_numpy(),
            "margin_a": (i_lim_a - rl.i_ka * 1000.0).to_numpy(),
        }))
        rt = n.res_trafo
        trafo_rows.append(pd.DataFrame({
            "hour": t,
            "trafo": n.trafo.index,
            "name": n.trafo.name.to_numpy(),
            "hv_bus": n.trafo.hv_bus.to_numpy(),
            "lv_bus": n.trafo.lv_bus.to_numpy(),
            "sn_mva": n.trafo.sn_mva.to_numpy(),
            "p_hv_mw": rt.p_hv_mw.to_numpy(),
            "q_hv_mvar": rt.q_hv_mvar.to_numpy(),
            "loading_pct": rt.loading_percent.to_numpy(),
        }))

    lines = pd.concat(line_rows, ignore_index=True)
    trafos = pd.concat(trafo_rows, ignore_index=True)
    lines["overload"] = lines.loading_pct > loading_max_pct
    trafos["overload"] = trafos.loading_pct > loading_max_pct
    return lines, trafos


def overload_summary(lines: pd.DataFrame, trafos: pd.DataFrame) -> pd.DataFrame:
    """Una fila por elemento sobrecargado: horas afectadas y peor caso."""
    rows = []
    for kind, df, key in (("línea", lines, "line"), ("trafo", trafos, "trafo")):
        for elem, g in df[df.overload].groupby(key):
            worst = g.loc[g.loading_pct.idxmax()]
            rows.append({
                "tipo": kind,
                "id": elem,
                "nombre": worst["name"],
                "horas": ", ".join(str(h) for h in g.hour),
                "carga_max_pct": round(float(worst.loading_pct), 1),
                "hora_peor": int(worst.hour),
                "i_a": round(float(worst.i_a), 1) if kind == "línea" else None,
                "i_max_a": round(float(worst.i_max_a), 1) if kind == "línea" else None,
                "exceso_a": round(-float(worst.margin_a), 1) if kind == "línea" else None,
            })
    return pd.DataFrame(rows)


def main(scenario_path: Path = DEFAULT_SCENARIO) -> dict:
    sc = load_scenario(Path(scenario_path))
    name = sc["scenario"]["name"]
    loading_max = float(sc["limits"]["loading_max_percent"])

    net = build_network(sc)
    profiles = build_profiles(sc)
    lines, trafos = branch_timeseries(net, profiles, loading_max)
    summary = overload_summary(lines, trafos)

    out_dir = results_dir(name) / "simulacion"
    out_dir.mkdir(parents=True, exist_ok=True)
    lines.round(4).to_csv(out_dir / "lineas.csv", index=False)
    trafos.round(4).to_csv(out_dir / "trafos.csv", index=False)
    summary.to_csv(out_dir / "sobrecargas.csv", index=False)

    print(f"Escenario {name}: {len(profiles)} h, {len(net.line)} líneas, {len(net.trafo)} trafos. "
          f"Criterio: carga > {loading_max:g} %")
    peak = lines.loc[lines.groupby("line").loading_pct.idxmax()].nlargest(5, "loading_pct")
    print("\nLíneas más cargadas (máximo de las 24 h):")
    print(peak[["name", "hour", "i_a", "i_max_a", "loading_pct"]]
          .rename(columns={"name": "línea", "hour": "hora", "i_a": "I (A)", "i_max_a": "I máx (A)",
                           "loading_pct": "carga (%)"})
          .round(1).to_string(index=False))
    tpeak = trafos.loc[trafos.groupby("trafo").loading_pct.idxmax()]
    print("\nTransformadores (máximo de las 24 h):")
    print(tpeak[["name", "hour", "sn_mva", "loading_pct"]]
          .rename(columns={"name": "trafo", "hour": "hora", "sn_mva": "Sn (MVA)", "loading_pct": "carga (%)"})
          .round(1).to_string(index=False))
    print("\nSobrecargas:" if len(summary) else "\nSobrecargas: ninguna")
    if len(summary):
        print(summary.to_string(index=False))
    print(f"\nResultados en {out_dir.relative_to(PROJECT_ROOT)}/: lineas.csv, trafos.csv, sobrecargas.csv")
    return {"lines": lines, "trafos": trafos, "overloads": summary}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario", type=Path, default=DEFAULT_SCENARIO)
    main(parser.parse_args().scenario)
