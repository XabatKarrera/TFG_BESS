"""Coste anual de los escenarios de 2050 con flexibilidad (trafos reforzados + flexibilidad [+ baterías]).

Coste para la red = trafos (anualidad + O&M de la repotenciación) + flexibilidad (precio × MWh reducidos)
+ baterías (anualidad + O&M). Sin Δ pérdidas: se compara con el refuerzo completo sin su ahorro de
pérdidas y con él (leídos de results/comparacion_anual/costes.csv).
Uso: python scripts/analisis/resumen_flex.py
"""
from bess_research.config import results_dir
import json
from pathlib import Path

import pandas as pd

from bess_research.config import load_scenario
from bess_research.costes import crf

ESC = ["flex_hibrido_2050_anual_p25", "flex_hibrido_2050_anual_p50", "flex_hibrido_2050_anual_p100",
       "flex_hibrido_2050_anual_p200", "flex_bat_hibrido_2050_anual_p100"]
acts = pd.read_csv(results_dir("sin_actuar_2050_anual") / "repotenciacion" / "acciones.csv")
trafos = float(acts[acts["tipo"].astype(str).str.startswith("trafo")]["anual_eur"].sum())
filas = []
for s in ESC:
    d = results_dir(s)
    if not (d / "summary.json").exists():
        filas.append({"escenario": s, "nota": "sin resultados"}); continue
    sc = load_scenario(Path(f"config/scenarios/{s}.yaml")); c = sc["costs"]; f = sc["flexibility"]
    j = json.load(open(d / "summary.json")); op = pd.read_parquet(d / "bess_operation.parquet")
    dt = float(sc["time"]["timestep_hours"])
    flex_mwh = float(op.p_flex_mw.sum() * dt)
    capex_b = sum(c["capex_energy_eur_per_mwh"] * i["e_n_mwh"] + c["capex_power_eur_per_mw"] * i["p_n_mw"]
                  + c["capex_fixed_eur_per_site"] for i in j["installed"])
    bat = capex_b * (crf(c["discount_rate"], c["lifetime_years"]) + c["om_pct_capex_year"])
    flex = f["price_eur_mwh"] * flex_mwh
    a = j["ac"]["con_bess"]
    filas.append({"escenario": s, "precio_flex": f["price_eur_mwh"], "flex_MWh": round(flex_mwh),
                  "pico_flex_MW": round(op.groupby("time").p_flex_mw.sum().max(), 2),
                  "baterias": [(i["bus"], round(i["p_n_mw"], 2), round(i["e_n_mwh"], 2)) for i in j["installed"]],
                  "trafos_k€": round(trafos / 1e3, 1), "flex_k€": round(flex / 1e3, 1), "bat_k€": round(bat / 1e3, 1),
                  "total_k€": round((trafos + flex + bat) / 1e3, 1),
                  "carga_max_%": max(a["max_line_loading_pct"], a["max_trafo_loading_pct"]),
                  "violaciones": a["loading_violations"]})
print(pd.DataFrame(filas).to_string(index=False))
_c = pd.read_csv("results/comparacion_anual/costes.csv")
_r = _c[(_c.anio == "2050_anual") & (_c.clave == "refuerzo")].iloc[0]
print(f"\nReferencia: refuerzo completo 2050 = {(_r.coste_anual_red_eur_anio - _r.delta_perdidas_eur_anio) / 1e3:.1f} k€/año "
      f"(sin ahorro de pérdidas) / {_r.coste_anual_red_eur_anio / 1e3:.1f} k€/año (con él), de comparacion_anual/costes.csv")
