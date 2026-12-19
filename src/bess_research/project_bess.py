"""Demostración integrada: comprueba el entorno de extremo a extremo.

    python -m bess_research.project_bess [--scenario config/scenarios/demo_cigre_mv.yaml]

Pasos:
 1. Red de prueba (CIGRE MV) y perfiles de 24 h (demanda, PV con pvlib, precio).
 2. Caso base sin baterías: flujo AC hora a hora (tensiones, pérdidas, cargas).
 3. Linealización de la red alrededor del caso base (sensibilidades AC).
 4. Optimización MILP con Pyomo + HiGHS (y Gurobi si está disponible).
 5. Validación de la solución con flujos AC. Si el AC incumple límites que el modelo
    lineal daba por cumplidos, se linealiza de nuevo alrededor de la operación
    obtenida y se vuelve a optimizar (linealización sucesiva, máx. 5 iteraciones).
 6. Comprobación independiente del balance de energía con simulate_bess.
 7. Resultados (Parquet/CSV) y figuras comparativas.

La solución es óptima para el modelo LINEALIZADO. La validación AC comprueba su
factibilidad y prestaciones, pero no demuestra que sea óptima para el modelo AC.
"""

from __future__ import annotations
from .config import results_dir

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyomo.environ as pyo

import gc

from .bess_model import simulate_bess
from .dias_representativos import aplicar as aplicar_dias_representativos
from .config import PROJECT_ROOT, load_scenario
from .linearization import linearize
from .network import build_network, build_profiles
from .optimization import (available_solvers, build_model, extract, fix_no_battery, fix_sites,
                           linear_voltages, net_injections, solve)
from .plotting import plot_results
from .validation import ac_timeseries

DEFAULT_SCENARIO = PROJECT_ROOT / "config" / "scenarios" / "demo_cigre_mv.yaml"


def _energy_balance_check(op: pd.DataFrame, design: pd.DataFrame, sc: dict) -> float:
    """Reproduce la operación óptima con simulate_bess y devuelve la máxima diferencia de SOC."""
    bat, dt = sc["battery"], sc["time"]["timestep_hours"]
    worst = 0.0
    for _, d in design[design.installed == 1].iterrows():
        o = op[op.bus == d.bus].sort_values("time")
        sim = simulate_bess(
            soc_initial=bat["soc_initial"], capacity_mwh=d.e_n_mwh, power_max_mw=d.p_n_mw,
            eta_charge=bat["efficiency_charge"], eta_discharge=bat["efficiency_discharge"],
            soc_min=bat["soc_min"], soc_max=bat["soc_max"],
            power_schedule_mw=(o.p_discharge_mw - o.p_charge_mw).to_numpy(), dt_h=dt,
        )
        worst = max(worst, float(np.abs(sim.soc.to_numpy() - o.soc_end.to_numpy()).max()))
    return worst


def optimize_successive(net, profiles, sc: dict, lin0, cands: list[int], delta: float):
    """Optimización + validación AC con linealización sucesiva en dos fases.

    Devuelve (mejor iteración como dict, tabla de iteraciones, número de la última iteración).
    """
    # Linealización sucesiva en dos fases:
    #   A) Emplazamientos libres. Si el AC incumple límites, se linealiza de nuevo alrededor
    #      de la operación obtenida y se vuelve a optimizar.
    #   B) Si los emplazamientos oscilan (A → B → A) o se agotan las iteraciones con
    #      violaciones, se FIJAN los de la mejor iteración y se re-linealiza alrededor de su
    #      propia operación; solo se reajustan tamaños y operación. La linealización es
    #      precisa cerca de su punto, y en la fase A la mejor solución puede no haberse
    #      linealizado nunca alrededor de sí misma.
    # Se conserva la MEJOR iteración (menos violaciones AC y, a igualdad, menor objetivo).
    lin, iterations, best, site_sets, fixed = lin0, [], None, [], None
    max_it = sc["linearization"].get("max_iterations", 5)
    it = 0
    while True:
        it += 1
        m = sol = None  # libera el modelo de la iteración anterior antes de construir el nuevo
        gc.collect()
        m = build_model(lin, profiles, sc, net=net)
        if fixed is not None:
            fix_sites(m, lin, fixed)
        sol = solve(m, sc.get("solver", {}).get("name", "appsi_highs"), sc.get("solver", {}).get("mip_gap", 1e-4), sc.get("solver", {}).get("time_limit_s", 120), sc.get("solver", {}).get("tee", False))
        # Holgura que usa el PROPIO modelo lineal (% de carga · h): si es > 0, el límite no se
        # puede cumplir ni en el modelo lineal (tamaño máximo, nº de emplazamientos...), y
        # re-linealizar no lo arregla: es una violación estructural, no un error de linealización.
        slack = float(sum(pyo.value(m.sx[r, t]) for r in m.R for t in m.T))
        # elemento·hora en que el modelo lineal admite sobrecarga (holgura > 0,01 %)
        n_lin = int(sum(1 for r in m.R for t in m.T if pyo.value(m.sx[r, t]) > 0.01))
        design, op = extract(m, lin, profiles)
        # Baterías instaladas + nudos con flexibilidad de demanda (aunque no tengan batería)
        flex_buses = op.loc[op["p_flex_mw"].abs() > 1e-9, "bus"].unique() if "p_flex_mw" in op else []
        op_inst = op[op.bus.isin(design[design.installed == 1].bus) | op.bus.isin(flex_buses)]
        bess_ac, v_bess = ac_timeseries(net, profiles, op_inst, sc["limits"], workers=sc["linearization"].get("workers", 1))
        v_lin = linear_voltages(m, lin)
        lin_err = float(np.abs(v_lin - v_bess).max())
        n_viol = int(bess_ac.n_voltage_violations.sum() + bess_ac.n_loading_violations.sum())
        sites = design[design.installed == 1][["bus", "p_n_mw", "e_n_mwh"]].round(2).to_dict("records")
        phase = "A" if fixed is None else "B"
        iterations.append({"iteration": it, "phase": phase, "objective_eur": sol["objective_eur"],
                           "sites": str(sites), "max_linear_error_pu": lin_err, "ac_v_min_pu": float(v_bess.min()),
                           "ac_max_loading_pct": float(max(bess_ac.max_line_loading_pct.max(),
                                                           bess_ac.max_trafo_loading_pct.max())),
                           "ac_violations": n_viol, "linear_loading_slack_pct_h": slack,
                           "linear_violated_element_hours": n_lin})
        print(f"[5] Iteración {it} ({phase}): {sites}, objetivo={sol['objective_eur']:.1f} EUR, "
              f"error lineal máx.={lin_err:.4f} pu, Vmin AC={v_bess.min():.4f} pu, "
              f"carga máx. AC={iterations[-1]['ac_max_loading_pct']:.1f} %, violaciones AC={n_viol}, "
              f"holgura lineal={slack:.1f} %·h en {n_lin} elemento·h")
        if best is None or (n_viol, sol["objective_eur"]) < (best["n_viol"], best["sol"]["objective_eur"]):
            best = {"it": it, "p_inj": net_injections(m), "lin": lin, "sol": sol, "design": design, "op": op, "op_inst": op_inst,
                    "bess_ac": bess_ac, "v_bess": v_bess, "v_lin": v_lin, "lin_err": lin_err, "n_viol": n_viol,
                    "fixed": fixed, "slack": slack}
        if n_viol == 0:
            break
        # Estructural solo si el AC ve más o menos lo que admite el modelo lineal; si ve muchas
        # más violaciones, es error de linealización y toca re-linealizar.
        if slack > 1.0 and best["slack"] > 1.0 and n_viol <= 1.5 * max(n_lin, 1):
            print("[5] El modelo lineal no puede cumplir el límite de carga (holgura > 0): las violaciones son "
                  "estructurales (tamaño máximo o nº de emplazamientos), no de linealización; se detiene el bucle.")
            break
        if fixed is None:
            site_sets.append(frozenset(int(s["bus"]) for s in sites))
            oscillates = len(site_sets) >= 3 and site_sets[-1] == site_sets[-3] != site_sets[-2]
            if oscillates or len(site_sets) >= max_it:
                fixed = sorted(int(b) for b in best["design"].loc[best["design"].installed == 1, "bus"])
                print(f"[5] {'Los emplazamientos oscilan' if oscillates else 'Sin convergencia'}: se fijan "
                      f"los de la iteración {best['it']} ({fixed}) y se re-linealiza alrededor de su operación.")
                lin, fixed_it0 = linearize(net, profiles, cands, delta, p_ref=best["p_inj"], workers=sc["linearization"].get("workers", 1)), it
                continue
        elif it - fixed_it0 >= max_it:
            break
        lin = linearize(net, profiles, cands, delta, p_ref=net_injections(m), workers=sc["linearization"].get("workers", 1))
    return best, iterations, it


def main(scenario_path: Path = DEFAULT_SCENARIO) -> dict:
    sc = load_scenario(Path(scenario_path))
    name = sc["scenario"]["name"]
    out_dir = results_dir(name)
    fig_dir = out_dir / "figuras"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    # 1-2. Red, perfiles y caso base AC
    net = build_network(sc)
    profiles = aplicar_dias_representativos(build_profiles(sc), sc)
    base_ac, v_base = ac_timeseries(net, profiles, None, sc["limits"], workers=sc["linearization"].get("workers", 1))
    print(f"[1-2] Caso base AC: Vmin={base_ac.v_min_pu.min():.4f} pu, "
          f"carga máx. trafo={base_ac.max_trafo_loading_pct.max():.1f} %, "
          f"pérdidas={base_ac.losses_mw.sum():.3f} MWh/día, "
          f"violaciones de tensión={base_ac.n_voltage_violations.sum()}")

    # 3. Linealización alrededor del caso base (sin baterías)
    cands = sc["battery"]["candidate_buses"]
    delta = sc["linearization"]["perturbation_mw"]
    lin0 = linearize(net, profiles, cands, delta, workers=sc["linearization"].get("workers", 1))
    print(f"[3] Linealización: {len(profiles)} h x {len(cands)} candidatos")

    # 4. Solvers disponibles
    solvers = available_solvers()
    print(f"[4] Solvers disponibles: {solvers}")
    if not solvers["appsi_highs"]:
        raise RuntimeError("HiGHS no está disponible en el entorno.")

    # 4-5. Optimización + validación AC (linealización sucesiva; ver optimize_successive)
    best, iterations, it = optimize_successive(net, profiles, sc, lin0, cands, delta)
    if best["n_viol"] > 0:
        print(f"[5] AVISO: persisten {best['n_viol']} violaciones AC en la mejor iteración "
              f"(holgura del modelo lineal: {best['slack']:.1f} %·h).")
    if best["it"] != it:
        print(f"[5] Se toma la iteración {best['it']} (la mejor), no la última ({it}).")
    lin, sol, design, op, op_inst, bess_ac, v_bess, v_lin = (
        best[k] for k in ("lin", "sol", "design", "op", "op_inst", "bess_ac", "v_bess", "v_lin"))

    # Comparación con Gurobi (si hay licencia) sobre el mismo modelo final
    gurobi_obj = None
    so = sc.get("solver", {})
    so_args = (so.get("mip_gap", 1e-4), so.get("time_limit_s", 120), so.get("tee", False))
    if solvers["gurobi_direct"] and so.get("name", "appsi_highs") != "gurobi_direct" and so.get("compare_gurobi", True):
        mg = build_model(lin, profiles, sc, net=net)
        if best["fixed"] is not None:
            fix_sites(mg, lin, best["fixed"])
        gurobi_obj = solve(mg, "gurobi_direct", *so_args)["objective_eur"]
        del mg
        gc.collect()
        print(f"[4] Gurobi: objetivo={gurobi_obj:.1f} EUR (HiGHS: {sol['objective_eur']:.1f})")

    # Caso sin baterías con el mismo modelo lineal (referencia de coste)
    mb = build_model(lin0, profiles, sc, net=net)
    fix_no_battery(mb)
    base_obj = solve(mb, so.get("name", "appsi_highs"), *so_args)["objective_eur"]
    del mb
    gc.collect()

    # 6. Balance de energía independiente
    soc_diff = _energy_balance_check(op, design, sc)
    simultaneous = int(((op.p_charge_mw > 1e-6) & (op.p_discharge_mw > 1e-6)).sum())
    print(f"[6] simulate_bess vs optimización: máx. |ΔSOC|={soc_diff:.2e}; "
          f"horas con carga y descarga simultáneas={simultaneous}")

    # 7. Guardado y figuras
    comparison = pd.concat({"sin_bess": base_ac.set_index("time"), "con_bess": bess_ac.set_index("time")}, axis=1)
    comparison.to_parquet(out_dir / "ac_comparison.parquet")
    op.to_parquet(out_dir / "bess_operation.parquet")
    profiles.to_parquet(out_dir / "profiles.parquet")
    design.to_csv(out_dir / "design.csv", index=False)
    pd.DataFrame(iterations).to_csv(out_dir / "iterations.csv", index=False)

    summary = {
        "scenario": name,
        "installed": design[design.installed == 1].round(3).to_dict("records"),
        "objective_linear_model_eur_day": {"sin_bess": round(base_obj, 1), "con_bess": round(sol["objective_eur"], 1),
                                           "gurobi_con_bess": None if gurobi_obj is None else round(gurobi_obj, 1)},
        "ac": {
            k: {"v_min_pu": round(float(df.v_min_pu.min()), 4),
                "max_line_loading_pct": round(float(df.max_line_loading_pct.max()), 1),
                "max_trafo_loading_pct": round(float(df.max_trafo_loading_pct.max()), 1),
                "losses_mwh_day": round(float(df.losses_mw.sum()), 3),
                "voltage_violations": int(df.n_voltage_violations.sum()),
                "loading_violations": int(df.n_loading_violations.sum())}
            for k, df in (("sin_bess", base_ac), ("con_bess", bess_ac))
        },
        "iterations": len(iterations),
        "best_iteration": best["it"],
        "fixed_sites": best["fixed"],
        "linear_loading_slack_pct_h": round(best["slack"], 2),
        "max_linear_error_pu": round(best["lin_err"], 4),
        "energy_balance_max_soc_diff": soc_diff,
        "simultaneous_charge_discharge_hours": simultaneous,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    figs = plot_results(profiles, base_ac, bess_ac, op_inst, v_lin, v_bess, sc, fig_dir, name)
    print(f"[7] Resultados en {out_dir.relative_to(PROJECT_ROOT)}; figuras: "
          + ", ".join(str(f.relative_to(PROJECT_ROOT)) for f in figs))
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario", type=Path, default=DEFAULT_SCENARIO)
    main(parser.parse_args().scenario)

