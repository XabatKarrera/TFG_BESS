"""Compara la carga lineal (MILP) con la AC en las horas de congestión del híbrido de 2030.

Ligero: linealiza solo las horas en que, sin batería, alguna línea pasa del 80 % (≈ 6 h)
y no lanza ningún MILP. Uso, desde la raíz del repo:
    python scripts/revision/lin_vs_ac_2030.py [escenario.yaml]
"""
import glob
import sys

import numpy as np
import pandas as pd

from bess_research.config import load_scenario
from bess_research.linearization import linear_loading, linearize
from bess_research.network import build_network, build_profiles

R = "results/2030/baterias_hibrido_2030_anual"
yaml = sys.argv[1] if len(sys.argv) > 1 else glob.glob("config/scenarios/2030/**/baterias_hibrido_2030_anual.yaml", recursive=True)[0]
print("escenario:", yaml)
sc = load_scenario(yaml)
net = build_network(sc)
prof = build_profiles(sc)
print("trafos (MVA):", net.trafo.sn_mva.tolist())

ac = pd.read_parquet(f"{R}/ac_comparison.parquet")
op = pd.read_parquet(f"{R}/bess_operation.parquet")
cands = sorted(op.bus.unique().tolist())
h = ac[ac[("sin_bess", "max_line_loading_pct")] > 80].index
pos = prof.index.get_indexer(h)
assert (pos >= 0).all(), "las horas de ac_comparison no están en los perfiles"
p6 = prof.iloc[pos]
pn = (op.assign(p=op.p_discharge_mw - op.p_charge_mw)
        .pivot(index="time", columns="bus", values="p").reindex(index=h, columns=cands).to_numpy())

lcfg = sc["linearization"]
delta = lcfg.get("delta_mw", lcfg.get("delta", 0.1))
lmax = float(sc["limits"]["loading_max_percent"]) if "limits" in sc else 80.0
lm = lmax - lcfg.get("loading_margin_percent", 0.0)
print(f"delta = {delta} MW; límite = {lmax} %; límite con margen = {lm} %; candidatos = {cands}")

lin0 = linearize(net, p6, cands, delta)               # punto sin batería (p_ref = 0), como la iteración 1
lin1 = linearize(net, p6, cands, delta, p_ref=pn)     # punto con el despacho real: loading0 = carga AC
lin_pred = linear_loading(lin0, pn)                   # |I| lineal
lp = lin0.loading_p0 + np.einsum("trc,tc->tr", lin0.dloading_p, pn - lin0.p_ref)
cap = np.sqrt(np.maximum(lm ** 2 - lin0.loading_q0 ** 2, 0.0))

names = lin0.branch_names
etiquetas = {f"line_{i}": f"Line {n}" if not str(n).startswith("Line") else str(n) for i, n in net.line.name.items()}
k10 = cands.index(10) if 10 in cands else None
filas = []
for ti, t in enumerate(h):
    # Ramas que importan: las cargadas sin batería por encima del 75 %
    for r in np.where(lin0.loading0[ti] > 75)[0]:
        filas.append({
            "hora": t.strftime("%d-%m %H h"),
            "rama": etiquetas.get(names[r], names[r]),
            "AC_sin": lin0.loading0[ti, r],
            "P10_MW": pn[ti, k10] if k10 is not None else np.nan,
            "lineal": lin_pred[ti, r],
            "AC_con": lin1.loading0[ti, r],
            "error_pts": lin_pred[ti, r] - lin1.loading0[ti, r],
            "L_P": lp[ti, r],
            "cap_L_P": cap[ti, r],
            "activa": abs(abs(lp[ti, r]) - cap[ti, r]) < 0.05,
            "sens_lin_%/MW": -lin0.dloading_p[ti, r, k10] if k10 is not None else np.nan,
        })
df = pd.DataFrame(filas)
pd.set_option("display.width", 200)
print(df.round(3).to_string(index=False))
print("\nerror medio lineal − AC en las ramas activas (puntos):",
      round(df.loc[df.activa, "error_pts"].mean(), 3) if df.activa.any() else "ninguna activa")
