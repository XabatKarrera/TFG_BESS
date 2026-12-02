"""Resumen de las mejoras del artículo 1: barrido de f (2050) y capacidad de acogida re-optimizada.

Uso (raíz del repo): python scripts/articulo/resumen_mejoras.py
Solo lee results/; no simula. Escribe results/articulo/mejoras.csv.

Coste anual para la red con el mismo criterio que la comparación (comparacion.valoracion):
trafos del refuerzo si el escenario es híbrido (40 años) + baterías (anualidad a 15 años + O&M +
degradación) + pago de la flexibilidad + Δ pérdidas frente a sin_actuar al precio OMIE 2025.
Las referencias sin cliente nuevo deben dar lo mismo que costes.csv (74,8 y 172,6 k€/año):
si no, el resumen no es comparable y hay que avisar.
En los casos con cliente nuevo, Δ pérdidas incluye las pérdidas que causa el propio cliente
(también las tendría el refuerzo): el incremento frente a la referencia las sobrestima un poco.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from bess_research.comparacion.valoracion import battery_capex, precio_pago_flex
from bess_research.config import PROJECT_ROOT, load_scenario, results_dir, scenario_path
from bess_research.costes import annualized_cost
from bess_research.network import build_profiles

GRUPOS = {
    "Barrido de f (2050, híbrido con flexibilidad a 25 €/MWh)": [
        "flex_hibrido_2050_anual_p25", *['flex_hibrido_2050_anual_p25_f50', 'flex_hibrido_2050_anual_p25_f30', 'flex_hibrido_2050_anual_p25_f20']],
    "Capacidad de acogida re-optimizada, 2030 (híbrido con batería, nudo 10)": [
        "baterias_hibrido_2030_anual", *['hc_hibrido_2030_n10_firme_1p0', 'hc_hibrido_2030_n10_flexible_1p0', 'hc_hibrido_2030_n10_firme_1p9', 'hc_hibrido_2030_n10_flexible_2p2']],
    "Capacidad de acogida re-optimizada, 2050 (híbrido con flexibilidad, nudo 10)": [
        "flex_hibrido_2050_anual_p25", *['hc_flex_2050_n10_firme_0p5', 'hc_flex_2050_n10_flexible_0p5', 'hc_flex_2050_n10_flexible_1p4']],
}
_CACHE: dict[str, tuple[np.ndarray, float]] = {}


def precio_y_perdidas0(year: str) -> tuple[np.ndarray, float]:
    """Precio de mercado de 2025 y coste de las pérdidas de sin_actuar (€), como en cost_table."""
    if year not in _CACHE:
        sc = load_scenario(scenario_path(f"sin_actuar_{year}_anual"))
        price = build_profiles(sc).price_eur_mwh.to_numpy()
        h = pd.read_csv(PROJECT_ROOT / "results" / "comparacion_anual" / f"{year}_anual" / "sin_actuar" / "horas.csv",
                        usecols=["perdidas_mw"])
        _CACHE[year] = (price, float((price * h.perdidas_mw.to_numpy()).sum()))
    return _CACHE[year]


def resumen(nombre: str) -> dict:
    d = results_dir(nombre)
    if not (d / "summary.json").is_file():
        return {"escenario": nombre, "estado": "sin resultados"}
    sc = load_scenario(scenario_path(nombre))
    costs, reinf = sc["costs"], sc["reinforcement"]
    rate = costs["discount_rate"]
    year = "2030" if "2030" in nombre else "2050"
    price, perd0 = precio_y_perdidas0(year)

    summ = json.loads((d / "summary.json").read_text(encoding="utf-8"))
    ac = summ["ac"]["con_bess"]
    factible = (ac["loading_violations"] == 0 and ac["voltage_violations"] == 0
                and float(summ.get("linear_loading_slack_pct_h") or 0.0) <= 1e-6)

    design = pd.read_csv(d / "design.csv")
    design = design[design.installed == 1]
    op = pd.read_parquet(d / "bess_operation.parquet")
    perd = pd.read_parquet(d / "ac_comparison.parquet")[("con_bess", "losses_mw")].to_numpy()

    cb = battery_capex(design, costs) if len(design) else 0.0
    bat = annualized_cost(cb, cb * costs["om_pct_capex_year"], rate, costs["lifetime_years"]) if cb else 0.0
    degr = float(op.p_discharge_mw.sum() * costs["degradation_eur_per_mwh"])
    curt = op["p_curtail_mw"] if "p_curtail_mw" in op else op.get("p_flex_mw", pd.Series(0.0, index=op.index)).clip(lower=0)
    flex_on = bool((sc.get("flexibility") or {}).get("enabled", False))
    flex_mwh = float(curt.sum())
    pago = precio_pago_flex(sc.get("flexibility")) * flex_mwh if flex_on else 0.0
    por_nudo = curt.groupby(op["bus"]).sum()
    por_nudo = por_nudo[por_nudo > 0.5].sort_values(ascending=False).round(0)
    trafos = 0.0
    if "solo_trafo" in str(sc["network"]["folder"]):
        acts = pd.read_csv(results_dir(f"sin_actuar_{year}_anual") / "repotenciacion" / "acciones.csv")
        tr = acts[acts["tipo"].astype(str).str.startswith("trafo")]
        trafos = annualized_cost(float(tr.capex_eur.sum()), float(tr.om_eur_year.sum()), rate, reinf["lifetime_years"])
    d_perd = float((price * perd).sum()) - perd0
    nd = sc.get("nueva_demanda") or {}
    return {
        "escenario": nombre, "estado": "factible" if factible else "NO factible",
        "cliente": f"{nd['p_mw']} MW {nd.get('acceso', 'firme')}" if nd else "-",
        "f": (sc.get("flexibility") or {}).get("max_share_of_load", 1.0) if flex_on else None,
        "bateria": ", ".join(f"n{int(r.bus)}: {r.p_n_mw:.2f} MW / {r.e_n_mwh:.2f} MWh" for r in design.itertuples()) or "-",
        "flex_mwh": round(flex_mwh, 0), "flex_pico_mw": round(float(curt.max()), 2),
        "flex_por_nudo_mwh": "; ".join(f"n{int(b)} {v:.0f}" for b, v in por_nudo.items()) or "-",
        "linea_max_pct": ac["max_line_loading_pct"], "trafo_max_pct": ac["max_trafo_loading_pct"],
        "trafos_keur": round(trafos / 1e3, 1), "baterias_keur": round((bat + degr) / 1e3, 1),
        "flex_keur": round(pago / 1e3, 1), "delta_perdidas_keur": round(d_perd / 1e3, 1),
        "coste_red_keur": round((trafos + bat + degr + pago + d_perd) / 1e3, 1),
    }


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_colwidth", 60)
    filas = []
    for titulo, nombres in GRUPOS.items():
        t = pd.DataFrame([resumen(n) for n in nombres])
        ref = t.iloc[0].get("coste_red_keur")
        if "coste_red_keur" in t and pd.notna(ref):
            t["incremento_keur"] = (t["coste_red_keur"] - ref).round(1)
        print(f"\n## {titulo}\n")
        print(t.drop(columns=[c for c in ("flex_por_nudo_mwh",) if c in t]).to_string(index=False))
        if "flex_por_nudo_mwh" in t:
            print("\nFlexibilidad por nudo (MWh/año):")
            for r in t.itertuples():
                print(f"  {r.escenario}: {getattr(r, 'flex_por_nudo_mwh', '-')}")
        t.insert(0, "grupo", titulo)
        filas.append(t)
    out = PROJECT_ROOT / "results" / "articulo" / "mejoras.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(filas).to_csv(out, index=False)
    print(f"\nTabla en {out.relative_to(PROJECT_ROOT)}")
