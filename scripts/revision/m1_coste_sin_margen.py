"""M1: coste anual del híbrido de 2030 sin margen de linealización, con las fórmulas de cost_table.

La red (trafo 0-1) es la misma que en el híbrido base, así que solo cambian:
- la batería: inversión anualizada + O&M;
- la degradación;
- las pérdidas, que se valoran con el precio de "sin actuar".
coste_sin_margen = coste_base + Δbatería + Δdegradación + Δpérdidas.

Comprobación previa: la degradación del caso base debe reproducir los 35.08 €/año de costes.csv.
Uso: python scripts/revision/m1_coste_sin_margen.py
"""
import glob

import numpy as np
import pandas as pd

from bess_research.comparacion.valoracion import battery_capex
from bess_research.config import load_scenario
from bess_research.costes import annualized_cost
from bess_research.network import build_profiles

BASE = "results/2030/baterias_hibrido_2030_anual"
SM = "results/2030/sensibilidades/baterias_hibrido_2030_anual_sin_margen"
COSTES = pd.read_csv("results/comparacion_anual/costes.csv")
fila = COSTES[(COSTES.anio == "2030_anual") & (COSTES.clave == "baterias_hibrido")].iloc[0]
REFUERZO = COSTES[(COSTES.anio == "2030_anual") & (COSTES.clave == "refuerzo")].iloc[0].coste_anual_red_eur_anio

sa = load_scenario(glob.glob("config/scenarios/2030/**/sin_actuar_2030_anual.yaml", recursive=True)[0])
costs, rate, dt = sa["costs"], sa["costs"]["discount_rate"], sa["time"]["timestep_hours"]
prof = build_profiles(sa)
price = pd.Series(prof.price_eur_mwh.to_numpy(), index=prof.index)


def partes(d):
    design = pd.read_csv(f"{d}/design.csv")
    design = design[design.installed == 1]
    op = pd.read_parquet(f"{d}/bess_operation.parquet")
    ac = pd.read_parquet(f"{d}/ac_comparison.parquet")
    cb = battery_capex(design, costs)
    bat = annualized_cost(cb, 0.0, rate, costs["lifetime_years"]) + cb * costs["om_pct_capex_year"]
    degr = float(op.p_discharge_mw.sum() * dt * costs["degradation_eur_per_mwh"])
    loss = ac[("con_bess", "losses_mw")]
    perd = float((price.reindex(loss.index).to_numpy() * loss.to_numpy() * dt).sum())
    return design, cb, bat, degr, perd


db, cbb, batb, degb, perb = partes(BASE)
ds, cbs, bats, degs, pers = partes(SM)
print(f"comprobación degradación base: {degb:.2f} €/año (costes.csv: {fila.degradacion_eur_anio:.2f})")
assert abs(degb - fila.degradacion_eur_anio) < 0.5, "no reproduce la degradación del caso base"

coste = fila.coste_anual_red_eur_anio + (bats - batb) + (degs - degb) + (pers - perb)
print(f"base:       {db[['bus','p_n_mw','e_n_mwh']].round(3).to_dict('records')}  capex bat {cbb:,.0f} €  coste {fila.coste_anual_red_eur_anio/1e3:.2f} k€/año")
print(f"sin margen: {ds[['bus','p_n_mw','e_n_mwh']].round(3).to_dict('records')}  capex bat {cbs:,.0f} €")
print(f"  Δ batería (anualidad + O&M) {(bats-batb)/1e3:+.2f} | Δ degradación {(degs-degb)/1e3:+.3f} | Δ pérdidas {(pers-perb)/1e3:+.3f} k€/año")
print(f"  coste híbrido sin margen: {coste/1e3:.2f} k€/año ({(coste/REFUERZO-1)*100:+.1f} % frente al refuerzo {REFUERZO/1e3:.1f})")
