"""Precio de corte de la flexibilidad y ventana de negociación (margen m de la distribuidora: 2, 3 y 4 %).

Precio de corte = coste anual de la obra que la flexibilidad evita: máximo que paga la distribuidora.
Precio pactado = precio de corte × (1 − m): la distribuidora ahorra m frente al refuerzo.
2030: proveedor = batería de un tercero (híbrido con arbitraje). Coste neto del proveedor =
      anualidad + O&M + degradación − ingresos de arbitraje (comparacion_anual/costes.csv). Pago en €/año.
2050: proveedor = reducción de demanda aguas abajo (trafos reforzados + flexibilidad). Pago en €/MWh.
Costes sin Δ pérdidas (mismo criterio que resumen_sensibilidades.py). Uso: python scripts/analisis/precio_corte.py
"""
import json
from pathlib import Path

import pandas as pd

from bess_research.config import load_scenario
from bess_research.costes import crf

R, C = Path("results"), Path("config/scenarios")
MARGENES = (0.0, 0.02, 0.03, 0.04)


def lineas_k(esc):
    f = R / esc / "repotenciacion" / "acciones.csv"
    if not f.exists():
        return None, "sin resultados"
    a = pd.read_csv(f)
    ln = a[~a["tipo"].astype(str).str.startswith("trafo")]
    return ln["anual_eur"].sum() / 1e3, (", ".join(ln["nombre"]) or "ninguna")


def bateria_k(esc):
    d = R / esc
    sc = load_scenario(C / f"{esc}.yaml"); c = sc["costs"]; dt = float(sc["time"]["timestep_hours"])
    j = json.load(open(d / "summary.json")); op = pd.read_parquet(d / "bess_operation.parquet")
    capex = sum(c["capex_energy_eur_per_mwh"] * i["e_n_mwh"] + c["capex_power_eur_per_mw"] * i["p_n_mw"]
                + c["capex_fixed_eur_per_site"] for i in j["installed"])
    degr = op.p_discharge_mw.sum() * dt * c["degradation_eur_per_mwh"]
    p_mw = sum(i["p_n_mw"] for i in j["installed"])
    return (capex * (crf(c["discount_rate"], c["lifetime_years"]) + c["om_pct_capex_year"]) + degr) / 1e3, p_mw


filas = []
# ---- 2030: batería de un tercero con arbitraje que alivia las líneas (híbrido) ----
evit, obras = lineas_k("sin_actuar_2030_anual")
esc = "baterias_hibrido_arbitraje_2030_anual"
if evit is not None and (R / esc / "summary.json").exists():
    coste_bat, p_mw = bateria_k(esc)
    cst = pd.read_csv(R / "comparacion_anual" / "costes.csv")
    arb = -float(cst.loc[(cst.anio == "2030_anual") & (cst.clave == "baterias_hibrido_arbitraje"), "arbitraje_eur_anio"].iloc[0]) / 1e3
    neto = coste_bat - arb
    for m in MARGENES:
        pago = evit * (1 - m)
        filas.append({"año": 2030, "proveedor": "batería de un tercero (arbitraje + flexibilidad)",
                      "obra evitada": obras, "coste obra evitada (k€/año)": round(evit, 1),
                      "margen m": f"{m:.0%}", "pago de la distribuidora": f"{pago:.1f} k€/año ({pago / p_mw:.0f} k€/MW·año)",
                      "ahorro distribuidora (k€/año)": round(evit - pago, 1),
                      "coste neto proveedor (k€/año)": round(neto, 1),
                      "beneficio proveedor (k€/año)": round(pago - neto, 1)})
# ---- 2050: reducción de demanda (trafos reforzados + flexibilidad en los nudos 5, 8 y 10) ----
for B, s in ((0, ""), (50, "_B50")):
    evit, obras = lineas_k(f"sin_actuar_2050_anual{s}")
    d = R / f"flex_hibrido_2050_anual_p25{s}"
    if evit is None or not (d / "bess_operation.parquet").exists():
        filas.append({"año": 2050, "proveedor": f"reducción de demanda (B = {B} %·h)", "obra evitada": "sin resultados"})
        continue
    op = pd.read_parquet(d / "bess_operation.parquet"); mwh = float(op.p_flex_mw.sum())
    corte = evit * 1e3 / mwh
    for m in MARGENES:
        precio = corte * (1 - m)
        filas.append({"año": 2050, "proveedor": f"reducción de demanda (B = {B} %·h)",
                      "obra evitada": obras, "coste obra evitada (k€/año)": round(evit, 1),
                      "margen m": f"{m:.0%}", "pago de la distribuidora": f"{precio:.1f} €/MWh × {mwh:.0f} MWh/año",
                      "ahorro distribuidora (k€/año)": round(evit * m, 1)})
df = pd.DataFrame(filas)
out = R / "flexibilidad"; out.mkdir(parents=True, exist_ok=True)
df.to_csv(out / "precio_corte.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60)
print(df.to_string(index=False))
print("\nm = 0 % es el precio de corte. Costes sin Δ pérdidas. Tabla en", out / "precio_corte.csv")
