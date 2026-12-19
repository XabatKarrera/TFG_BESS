"""Diagnóstico completo de un escenario (fase 7).

Resuelve el flujo de cargas AC hora a hora (con la regulación de tomas del escenario)
y detecta los problemas técnicos de la red:

- sobrecarga de líneas y trafos (carga > ``limits.loading_max_percent``);
- subtensiones y sobretensiones en los nudos de MT (fuera de
  ``[limits.v_min_pu, limits.v_max_pu]``); los nudos de AT y el de la red externa no
  se evalúan, porque su tensión la fija la red de transporte;
- flujo inverso en los trafos (P < 0 en el lado de AT: la red exporta hacia AT);
- toma del regulador en su tope (la regulación ya no puede corregir más);
- pérdidas de energía del día.

Guarda en ``results/<escenario>/diagnostico/``:

- ``horas.csv``: por hora, demanda (sin VE, total y por categoría), VE, FV, potencia neta
  de las baterías (si las hay), potencia en la subestación, pérdidas, tensión mínima y
  máxima de MT y carga máxima de líneas y trafos;
- ``nudos.csv``, ``lineas.csv``, ``trafos.csv``: resultados por elemento y hora;
- ``resumen.csv``: una fila por elemento y tipo de problema, con el valor y la hora
  peores y las horas afectadas.

Con ``operation`` (tabla de ``project_bess``: time, bus, p_charge_mw, p_discharge_mw) se
diagnostica la red con las baterías operando, como en ``validation.ac_timeseries``.

Uso:

    python -m bess_research.diagnostico --scenario config/scenarios/dia/sin_actuar_2030.yaml
"""

from __future__ import annotations
from .config import results_dir

import argparse
from pathlib import Path

import pandas as pd
import pandapower as pp

from .config import PROJECT_ROOT, load_scenario
from .network import build_network, build_profiles, network_at, run_ac
from .parallel import map_hours

SUMMARY_COLUMNS = ["tipo", "elemento", "nombre", "problema", "valor_peor", "unidad",
                   "hora_peor", "n_horas", "horas"]
REVERSE_FLOW_MW = 0.01   # por debajo de -10 kW se considera flujo inverso


def mv_buses(net: pp.pandapowerNet) -> list[int]:
    """Nudos de MT en servicio: todos salvo los de AT de los trafos y los de la red externa."""
    excluded = set(net.ext_grid.bus)
    if len(net.trafo):
        excluded |= set(net.trafo.hv_bus)
    in_service = net.bus.index[net.bus.in_service.astype(bool)]
    return [int(b) for b in in_service if b not in excluded]


def _diagnose_hour(args) -> tuple[dict, list, list, list]:
    """Diagnóstico de una hora. Función de módulo para poder repartirla entre procesos."""
    net, prof, t, ops_t, mv, is_ev, cats, v_min, v_max, l_max = args
    n = network_at(net, prof, t)
    bess = 0.0
    for bus, p in ops_t:
        if abs(p) > 1e-9:
            pp.create_storage(n, bus=bus, p_mw=p, max_e_mwh=0.0, name=f"BESS_{bus}")
            bess -= p
    row = {"hora": t,
           "demanda_mw": n.load.p_mw[~is_ev].sum(),
           **{f"demanda_{c}_mw": n.load.p_mw[(cats == c) & ~is_ev].sum() for c in sorted(set(cats[~is_ev]))},
           "ve_mw": n.load.p_mw[is_ev].sum(),
           "fv_mw": n.sgen.p_mw.sum() if len(n.sgen) else 0.0,
           "bess_mw": bess}
    try:
        run_ac(n)
    except Exception:
        return {**row, "convergido": False}, [], [], []

    nudos, lineas, trafos = [], [], []
    vm = n.res_bus.vm_pu.loc[mv]
    for b, v in vm.items():
        nudos.append({"hora": t, "nudo": b, "nombre": n.bus.at[b, "name"], "vm_pu": v,
                      "subtension": v < v_min, "sobretension": v > v_max})

    rl = n.res_line
    for i in n.line.index:
        lineas.append({"hora": t, "linea": i, "nombre": n.line.at[i, "name"],
                       "carga_pct": rl.at[i, "loading_percent"], "i_a": rl.at[i, "i_ka"] * 1000,
                       "p_from_mw": rl.at[i, "p_from_mw"], "q_from_mvar": rl.at[i, "q_from_mvar"],
                       "perdidas_mw": rl.at[i, "pl_mw"],
                       "sobrecarga": rl.at[i, "loading_percent"] > l_max})

    rt, tr = n.res_trafo, n.trafo
    for i in tr.index:
        pos = tr.at[i, "tap_pos"]
        at_limit = ("oltc" in tr.columns and bool(tr.at[i, "oltc"])
                    and pos in (tr.at[i, "tap_min"], tr.at[i, "tap_max"]))
        trafos.append({"hora": t, "trafo": i, "nombre": tr.at[i, "name"],
                       "carga_pct": rt.at[i, "loading_percent"], "p_hv_mw": rt.at[i, "p_hv_mw"],
                       "q_hv_mvar": rt.at[i, "q_hv_mvar"], "perdidas_mw": rt.at[i, "pl_mw"],
                       "toma": pos, "toma_en_tope": at_limit,
                       "sobrecarga": rt.at[i, "loading_percent"] > l_max,
                       "flujo_inverso": rt.at[i, "p_hv_mw"] < -REVERSE_FLOW_MW})

    row = {**row, "convergido": True,
           "p_subestacion_mw": rt.p_hv_mw.sum(),
           "perdidas_mw": rl.pl_mw.sum() + rt.pl_mw.sum(),
           "v_min_mt_pu": vm.min(), "v_max_mt_pu": vm.max(),
           "linea_max_pct": rl.loading_percent.max(),
           "trafo_max_pct": rt.loading_percent.max()}
    return row, nudos, lineas, trafos


def diagnose(scenario: dict, out_dir: Path | None = None,
             net: pp.pandapowerNet | None = None,
             operation: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    """Diagnóstico del escenario. Devuelve las tablas y, si se da ``out_dir``, las guarda en CSV.

    ``operation``: operación horaria de baterías (opcional). pandapower usa convención de
    carga para ``storage`` (p_mw > 0 = carga); en ``horas.bess_mw``, + = descarga.
    Las horas son independientes y se reparten entre ``linearization.workers`` procesos
    (0 = todos los núcleos, 1 = secuencial); el resultado no depende del reparto.
    """
    lim = scenario["limits"]
    v_min, v_max, l_max = lim["v_min_pu"], lim["v_max_pu"], lim["loading_max_percent"]
    workers = scenario.get("linearization", {}).get("workers", 1)
    net = build_network(scenario) if net is None else net   # red ya construida (p. ej. reforzada)
    prof = build_profiles(scenario)
    mv = mv_buses(net)
    is_ev = net.load.categoria.astype(str).str.startswith("ve_") if "categoria" in net.load else \
        pd.Series(False, index=net.load.index)
    cats = (net.load.categoria.astype(str).str.strip() if "categoria" in net.load
            else pd.Series("carga", index=net.load.index))

    # Operación de baterías por hora: [(bus, p_mw en convención de carga), ...]
    ops = [[] for _ in range(len(prof))]
    if operation is not None:
        pos = {ts: k for k, ts in enumerate(prof.index)}
        for _, r in operation.iterrows():
            k = pos.get(r.time)
            if k is not None:
                ops[k].append((int(r.bus), r.p_charge_mw - r.p_discharge_mw - getattr(r, "p_flex_mw", 0.0)))

    tasks = [(net, prof, t, ops[t], mv, is_ev, cats, v_min, v_max, l_max) for t in range(len(prof))]
    results = map_hours(_diagnose_hour, tasks, workers)

    horas = [r[0] for r in results]
    nudos = [x for r in results for x in r[1]]
    lineas = [x for r in results for x in r[2]]
    trafos = [x for r in results for x in r[3]]

    tables = {"horas": pd.DataFrame(horas), "nudos": pd.DataFrame(nudos),
              "lineas": pd.DataFrame(lineas), "trafos": pd.DataFrame(trafos)}
    _apply_load_criterion(tables, net, lim, scenario.get("time", {}).get("timestep_hours", 1.0), len(prof))
    tables["resumen"] = _summary(tables)
    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, df in tables.items():
            df.round(4).to_csv(out_dir / f"{name}.csv", index=False)
    return tables


def _events(df, flag, key, value, worst, tipo, problema, unidad) -> list[dict]:
    """Una fila por elemento con ``flag`` activo en alguna hora."""
    if df.empty or flag not in df:
        return []
    out = []
    for k, g in df[df[flag]].groupby(key):
        idx = g[value].idxmax() if worst == "max" else g[value].idxmin()
        out.append({"tipo": tipo, "elemento": int(k), "nombre": g.nombre.iloc[0], "problema": problema,
                    "valor_peor": round(float(g.at[idx, value]), 3), "unidad": unidad,
                    "hora_peor": int(g.at[idx, "hora"]), "n_horas": len(g),
                    "horas": ", ".join(str(h) for h in g.hora)})
    return out



def _apply_load_criterion(tables: dict, net, lim: dict, dt: float, n_steps: int) -> None:
    """Sobrecargas según el criterio anual (criterio_carga) y necesidad de flexibilidad.

    Reescribe la columna ``sobrecarga`` de lineas y trafos y añade las tablas
    ``flexibilidad`` (una fila por elemento) y ``flexibilidad_horaria`` (reducción de
    carga necesaria por hora para bajar al límite, en % y MVA).
    """
    import numpy as np
    from .criterio_carga import assess
    lmax = float(lim["loading_max_percent"])
    rated = {"línea": (np.sqrt(3) * net.bus.vn_kv.reindex(net.line.from_bus).to_numpy()
                       * net.line.max_i_ka.to_numpy() * net.line.get("parallel", 1)),
             "trafo": net.trafo.sn_mva.to_numpy()}
    rated = {"línea": dict(zip(net.line.index, np.atleast_1d(rated["línea"]))),
             "trafo": dict(zip(net.trafo.index, rated["trafo"]))}
    flex, flex_h = [], []
    for tipo, key, col in (("línea", "lineas", "linea"), ("trafo", "trafos", "trafo")):
        d = tables[key]
        if d.empty:
            continue
        piv = d.pivot(index="hora", columns=col, values="carga_pct").reindex(range(n_steps))
        crit = assess(piv.to_numpy(), lim, dt, n_steps * dt)
        viol = pd.DataFrame(crit["violacion"], index=piv.index, columns=piv.columns)
        d["sobrecarga"] = [bool(viol.at[h, e]) for h, e in zip(d.hora, d[col])]
        names = d.groupby(col).nombre.first()
        for j, e in enumerate(piv.columns):
            s = rated[tipo].get(e, np.nan)
            flex.append({"tipo": tipo, "elemento": e, "nombre": names.get(e, ""),
                         "carga_max_pct": crit["carga_max_pct"][j],
                         "horas_sobre_limite": int(crit["horas_sobre_limite"][j]),
                         "exceso_pct_h": crit["exceso_pct_h"][j],
                         "presupuesto_pct_h": crit["presupuesto_pct_h"],
                         "exceso_mvah": crit["exceso_pct_h"][j] / 100 * s,
                         "reduccion_max_mva": max(crit["carga_max_pct"][j] - lmax, 0) / 100 * s,
                         "horas_sobre_tope": int(crit["horas_sobre_tope"][j]),
                         "cumple": bool(crit["cumple"][j])})
            for h in np.nonzero(crit["exceso"][:, j] > 0)[0]:
                flex_h.append({"hora": int(piv.index[h]), "tipo": tipo, "elemento": e,
                               "exceso_pct": crit["exceso"][h, j],
                               "reduccion_mva": crit["exceso"][h, j] / 100 * s})
    tables["flexibilidad"] = pd.DataFrame(flex)
    tables["flexibilidad_horaria"] = pd.DataFrame(
        flex_h, columns=["hora", "tipo", "elemento", "exceso_pct", "reduccion_mva"])


def _summary(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = (_events(t["lineas"], "sobrecarga", "linea", "carga_pct", "max", "línea", "sobrecarga", "%")
            + _events(t["trafos"], "sobrecarga", "trafo", "carga_pct", "max", "trafo", "sobrecarga", "%")
            + _events(t["trafos"], "flujo_inverso", "trafo", "p_hv_mw", "min", "trafo", "flujo inverso", "MW")
            + _events(t["trafos"], "toma_en_tope", "trafo", "toma", "max", "trafo", "toma en su tope", "posición")
            + _events(t["nudos"], "subtension", "nudo", "vm_pu", "min", "nudo", "subtensión", "p.u.")
            + _events(t["nudos"], "sobretension", "nudo", "vm_pu", "max", "nudo", "sobretensión", "p.u."))
    return pd.DataFrame(rows, columns=SUMMARY_COLUMNS)


def _print_report(name: str, scenario: dict, t: dict[str, pd.DataFrame]) -> None:
    h = t["horas"]
    dt = scenario["time"]["timestep_hours"]
    lim = scenario["limits"]
    ok = h[h.convergido]
    print(f"Escenario {name}: {len(h)} h, {int((~h.convergido).sum())} sin converger. "
          f"Límites: V {lim['v_min_pu']}-{lim['v_max_pu']} p.u. (MT), carga <= {lim['loading_max_percent']} % "
          f"(presupuesto {lim.get('overload_budget_pct_h', 0.0)} %·h/año, tope {lim.get('loading_hard_max_percent', 100.0)} %)")
    if (~h.convergido).any():
        print(f"  Horas sin converger: {', '.join(str(x) for x in h.hora[~h.convergido])}")
    if ok.empty:
        return
    demand = (h.demanda_mw + h.ve_mw).sum() * dt
    losses = ok.perdidas_mw.sum() * dt
    print(f"\nEnergía del día: demanda {demand:.1f} MWh (VE {h.ve_mw.sum() * dt:.1f}), "
          f"FV {h.fv_mw.sum() * dt:.1f} MWh, pérdidas {losses:.2f} MWh ({100 * losses / demand:.2f} %)")
    peak = ok.loc[ok.p_subestacion_mw.idxmax()]
    export = ok[ok.p_subestacion_mw < -REVERSE_FLOW_MW]
    print(f"Subestación: punta {peak.p_subestacion_mw:.1f} MW a las {int(peak.hora)} h; "
          + (f"exporta hacia AT en {len(export)} h (máx. {-export.p_subestacion_mw.min():.1f} MW)"
             if len(export) else "sin flujo inverso"))
    lo, hi = ok.loc[ok.v_min_mt_pu.idxmin()], ok.loc[ok.v_max_mt_pu.idxmax()]
    print(f"Tensión MT: mínima {lo.v_min_mt_pu:.3f} p.u. ({int(lo.hora)} h), "
          f"máxima {hi.v_max_mt_pu:.3f} p.u. ({int(hi.hora)} h)")
    s = t["resumen"]
    print("\nProblemas:" + (" ninguno" if s.empty else ""))
    if not s.empty:
        print(s.drop(columns="horas").to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario", default="config/scenarios/dia/base.yaml")
    args = parser.parse_args()
    scenario = load_scenario(PROJECT_ROOT / args.scenario)
    name = scenario["scenario"]["name"]
    out_dir = results_dir(name) / "diagnostico"
    tables = diagnose(scenario, out_dir)
    _print_report(name, scenario, tables)
    print(f"\nResultados en {out_dir.relative_to(PROJECT_ROOT)}/: horas, nudos, lineas, trafos, resumen (.csv)")


if __name__ == "__main__":
    main()

