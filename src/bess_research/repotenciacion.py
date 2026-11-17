"""Fase 8: repotenciación de la red (escenario 3).

Método iterativo y reproducible:

1. Diagnóstico del escenario (``diagnostico.diagnose``) con el límite de carga de
   ``limits.loading_max_percent`` (80 %, criterio del tutor).
2. Cada línea por encima del límite se sustituye por el cable más pequeño del catálogo
   (``reinforcement.cable_catalog``) cuya intensidad admisible deja su corriente máxima por
   debajo del límite. Cada trafo por encima del límite se sustituye por la potencia
   normalizada más pequeña (``reinforcement.trafo_sizes_mva``) que lo deja por debajo,
   manteniendo su tensión de cortocircuito en %.
3. Se repite el diagnóstico con la red reforzada hasta que no quedan sobrecargas
   (máximo ``max_iter`` vueltas): cambiar un elemento redistribuye corrientes y pérdidas.
   Poda (``reinforcement.prune_lines``, activa por defecto): como cada vuelta refuerza a la vez
   todo lo que está sobrecargado, al final se intenta deshacer cada línea reforzada, de una en
   una y de la más cara a la más barata. Si la red sigue sin sobrecargas, el refuerzo se quita.
   Ejemplo: en 2050, al reforzar 1-2 y 2-3 la línea 3-8 baja al 79,97 % y no hace falta.
4. Las actuaciones se valoran con ``costes.py`` (Orden IET/2660/2015) y se anualizan con la
   vida útil regulatoria (40 años) y la tasa de ``costs.discount_rate``.

La red reforzada se guarda como copia de la carpeta de la red original, con line.csv y
trafo.csv modificados, para usarla en el escenario 3 como una red más.

Uso:

    python -m bess_research.repotenciacion --scenario config/scenarios/dia/sin_actuar_2030.yaml \
        --out-network networks/dia/cigre_mv_2030_refuerzo_dia
"""

from __future__ import annotations
from .config import results_dir

import argparse
import shutil
from pathlib import Path

import pandas as pd
import pandapower as pp

from .criterio_carga import design_value
from .config import PROJECT_ROOT, load_scenario
from .costes import annualized_cost, apply_cable, line_reinforcement_cost, load_cable_catalog, trafo_cost
from .diagnostico import diagnose
from .network import build_network


def pick_cable(i_a: float, limit_pct: float, catalog: pd.DataFrame, current_max_ka: float):
    """Cable más pequeño que deja ``i_a`` por debajo del límite y mejora el actual (o None)."""
    need_ka = i_a / 1000.0 / (limit_pct / 100.0)
    ok = catalog[(catalog.max_i_ka >= need_ka) & (catalog.max_i_ka > current_max_ka)]
    return None if ok.empty else ok.iloc[0]


def pick_trafo(s_peak_mva: float, limit_pct: float, sizes, current_mva: float):
    """Potencia normalizada más pequeña que deja ``s_peak_mva`` por debajo del límite (o None)."""
    need = s_peak_mva / (limit_pct / 100.0)
    for s in sorted(float(x) for x in sizes):
        if s >= need and s > current_mva:
            return s
    return None


LINE_COLS = ["r_ohm_per_km", "x_ohm_per_km", "c_nf_per_km", "max_i_ka", "std_type"]   # las de apply_cable


def _overloads(tables):
    s = tables["resumen"]
    return s[s.problema == "sobrecarga"]


def plan_reinforcement(scenario: dict, max_iter: int = 5):
    """Refuerza la red del escenario hasta quitar las sobrecargas.

    Devuelve (red reforzada, actuaciones, tablas del diagnóstico final, iteraciones).
    """
    lim = scenario["limits"]["loading_max_percent"]
    reinf = scenario["reinforcement"]
    dt = float(scenario["time"]["timestep_hours"])
    rate = scenario["costs"]["discount_rate"]
    catalog = load_cable_catalog(reinforcement=reinf)
    net = build_network(scenario)
    actions: dict = {}
    originals: dict = {}   # línea -> parámetros antes de reforzarla (para la poda)

    for it in range(1, max_iter + 1):
        tables = diagnose(scenario, net=net)
        over = _overloads(tables)
        horizon = len(tables["horas"]) * dt
        if over.empty:
            break
        for _, r in over.iterrows():
            i = int(r.elemento)
            if r.tipo == "línea":
                serie = tables["lineas"].loc[tables["lineas"].linea == i, "i_a"].to_numpy()
                i_a = design_value(serie, scenario["limits"], dt, horizon)  # = máximo si B = 0
                cable = pick_cable(i_a, lim, catalog, float(net.line.at[i, "max_i_ka"]))
                if cable is None:
                    raise RuntimeError(f"Ningún cable del catálogo deja la línea {i} ({net.line.at[i, 'name']}) "
                                       f"por debajo del {lim} % (corriente máxima {i_a:.0f} A)")
                key = ("línea", i)
                before = actions.get(key, {}).get(
                    "antes", f"{net.line.at[i, 'max_i_ka'] * 1000:.0f} A ({net.line.at[i, 'std_type']})")
                originals.setdefault(i, list(net.line.loc[i, LINE_COLS]))
                apply_cable(net, i, cable)
                length = float(net.line.at[i, "length_km"])
                actions[key] = {"tipo": "línea", "elemento": i, "nombre": net.line.at[i, "name"],
                                "antes": before, "despues": cable.nombre, "longitud_km": length,
                                **line_reinforcement_cost(length, cable)}
            else:
                serie = tables["trafos"].loc[tables["trafos"].trafo == i, "carga_pct"].to_numpy()
                load_pct = float(serie.max())
                sn = float(net.trafo.at[i, "sn_mva"])
                s_design = design_value(serie / 100.0 * sn, scenario["limits"], dt, horizon)  # = máximo si B = 0
                new = pick_trafo(s_design, lim, reinf["trafo_sizes_mva"], sn)
                if new is None:
                    raise RuntimeError(f"Ninguna potencia normalizada deja el trafo {i} ({net.trafo.at[i, 'name']}) "
                                       f"por debajo del {lim} % (carga máxima {load_pct:.1f} % de {sn:g} MVA)")
                key = ("trafo", i)
                before = actions.get(key, {}).get("antes", f"{sn:g} MVA")
                net.trafo.at[i, "sn_mva"] = new
                actions[key] = {"tipo": "trafo", "elemento": i, "nombre": net.trafo.at[i, "name"],
                                "antes": before, "despues": f"{new:g} MVA", "longitud_km": None,
                                **trafo_cost(new, reinf)}
    else:
        tables = diagnose(scenario, net=net)
        if not _overloads(tables).empty:
            raise RuntimeError(f"Quedan sobrecargas tras {max_iter} iteraciones de refuerzo")

    if reinf.get("prune_lines", True):
        tables = _prune_lines(scenario, net, actions, originals, tables)

    acts = pd.DataFrame(list(actions.values()),
                        columns=["tipo", "elemento", "nombre", "antes", "despues", "longitud_km",
                                 "capex_eur", "om_eur_year"])
    acts["anual_eur"] = [annualized_cost(c, o, rate, reinf["lifetime_years"])
                         for c, o in zip(acts.capex_eur, acts.om_eur_year)]
    return net, acts, tables, it


def _prune_lines(scenario: dict, net, actions: dict, originals: dict, tables: dict) -> dict:
    """Deshace, de una en una y de la más cara a la más barata, las líneas reforzadas que ya no
    hacen falta. Modifica ``net`` y ``actions``; devuelve el diagnóstico de la red final."""
    lineas = sorted((k for k in actions if k[0] == "línea"), key=lambda k: -actions[k]["capex_eur"])
    for key in lineas:
        i = key[1]
        reforzada = list(net.line.loc[i, LINE_COLS])
        net.line.loc[i, LINE_COLS] = originals[i]
        t = diagnose(scenario, net=net)
        if _overloads(t).empty:
            del actions[key]
            tables = t
        else:
            net.line.loc[i, LINE_COLS] = reforzada
    return tables


def save_reinforced_network(net: pp.pandapowerNet, acts: pd.DataFrame, src_folder, out_folder) -> Path:
    """Copia la carpeta de la red original y escribe en ella las líneas y trafos reforzados."""
    src, out = PROJECT_ROOT / src_folder, PROJECT_ROOT / out_folder
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(src, out)
    lines = acts.loc[acts.tipo == "línea", "elemento"].astype(int).tolist()
    trafos = acts.loc[acts.tipo == "trafo", "elemento"].astype(int).tolist()
    if lines:
        df = pd.read_csv(out / "line.csv", index_col="index")
        cols = ["std_type", "r_ohm_per_km", "x_ohm_per_km", "c_nf_per_km", "max_i_ka"]
        df.loc[lines, cols] = net.line.loc[lines, cols].values
        df.to_csv(out / "line.csv", index_label="index")
    if trafos:
        df = pd.read_csv(out / "trafo.csv", index_col="index")
        df.loc[trafos, "sn_mva"] = net.trafo.loc[trafos, "sn_mva"].values
        df.to_csv(out / "trafo.csv", index_label="index")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--out-network", required=True, help="carpeta donde guardar la red reforzada")
    args = parser.parse_args()
    sc = load_scenario(PROJECT_ROOT / args.scenario)
    name = sc["scenario"]["name"]
    net, acts, tables, it = plan_reinforcement(sc)
    out_dir = results_dir(name) / "repotenciacion"
    out_dir.mkdir(parents=True, exist_ok=True)
    acts.round(2).to_csv(out_dir / "acciones.csv", index=False)
    folder = save_reinforced_network(net, acts, sc["network"]["folder"], args.out_network)

    lim = sc["limits"]["loading_max_percent"]
    print(f"Escenario {name}: refuerzo hasta carga <= {lim} % ({it} iteraciones de diagnóstico)\n")
    if acts.empty:
        print("No hace falta ninguna actuación.")
    else:
        show = acts.copy()
        show["capex_eur"] = show.capex_eur.round(0)
        show["anual_eur"] = show.anual_eur.round(0)
        print(show.drop(columns=["om_eur_year"]).to_string(index=False))
        for tipo in ("línea", "trafo"):
            sub = acts[acts.tipo == tipo]
            if len(sub):
                print(f"\nTotal {tipo}s: inversión {sub.capex_eur.sum():,.0f} €, "
                      f"coste anual equivalente {sub.anual_eur.sum():,.0f} €/año")
        print(f"\nTOTAL: inversión {acts.capex_eur.sum():,.0f} €, "
              f"coste anual equivalente {acts.anual_eur.sum():,.0f} €/año")
    h = tables["horas"]
    print(f"\nRed reforzada: carga máx. línea {h.linea_max_pct.max():.1f} %, trafo {h.trafo_max_pct.max():.1f} %, "
          f"tensión MT {h.v_min_mt_pu.min():.3f}-{h.v_max_mt_pu.max():.3f} p.u.")
    print(f"Red guardada en {folder.relative_to(PROJECT_ROOT)}/ ; actuaciones en "
          f"{(out_dir / 'acciones.csv').relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
