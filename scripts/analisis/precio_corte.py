"""Precio de corte de la flexibilidad y ventana de negociación (margen m de la distribuidora).

Precio de corte = coste anual de la obra que la flexibilidad evita: lo máximo que paga la distribuidora.
Precio pactado = precio de corte × (1 − m): la distribuidora se queda la fracción m del ahorro.
"Reparto a medias": el pago queda a mitad de camino entre el coste del proveedor y el corte.

Dos criterios:
- con Δ pérdidas (vigente): coste de red completo de results/comparacion_anual/costes.csv. Las líneas
  reforzadas ahorran pérdidas que la flexibilidad no, así que el corte es menor.
- sin Δ pérdidas: solo la anualidad de las líneas evitadas (repotenciacion/acciones.csv). Se conserva
  como contraste y para B = 50, que no está en la comparación.
2030: proveedor = batería de un tercero (híbrido con arbitraje), pago en €/año. Margen máximo =
      1 − coste neto del proveedor / corte (por encima, el proveedor no cubre su coste).
2050: proveedor = reducción de demanda aguas abajo, pago en €/MWh. Su coste (coste de oportunidad)
      aún no se conoce: no hay margen máximo.
Uso: python scripts/analisis/precio_corte.py [--margenes 0 20 40 60]
"""
from bess_research.config import results_dir
import argparse
import json
from pathlib import Path

import pandas as pd

from bess_research.config import load_scenario
from bess_research.costes import crf

R, C = Path("results"), Path("config/scenarios")
COSTES = R / "comparacion_anual" / "costes.csv"


def lineas_k(esc):
    """Anualidad de las líneas reforzadas (k€/año, sin Δ pérdidas) y sus nombres."""
    f = results_dir(esc) / "repotenciacion" / "acciones.csv"
    if not f.exists():
        return None, "sin resultados"
    a = pd.read_csv(f)
    ln = a[~a["tipo"].astype(str).str.startswith("trafo")]
    return ln["anual_eur"].sum() / 1e3, (", ".join(ln["nombre"]) or "ninguna")


def bateria_k(esc):
    """Coste anual de la batería (anualidad + O&M + degradación, k€/año) y su potencia (MW)."""
    d = results_dir(esc)
    sc = load_scenario(C / f"{esc}.yaml"); c = sc["costs"]; dt = float(sc["time"]["timestep_hours"])
    j = json.load(open(d / "summary.json")); op = pd.read_parquet(d / "bess_operation.parquet")
    capex = sum(c["capex_energy_eur_per_mwh"] * i["e_n_mwh"] + c["capex_power_eur_per_mw"] * i["p_n_mw"]
                + c["capex_fixed_eur_per_site"] for i in j["installed"])
    degr = op.p_discharge_mw.sum() * dt * c["degradation_eur_per_mwh"]
    p_mw = sum(i["p_n_mw"] for i in j["installed"])
    return (capex * (crf(c["discount_rate"], c["lifetime_years"]) + c["om_pct_capex_year"]) + degr) / 1e3, p_mw


def valor(cst, anio, clave, col="coste_anual_red_eur_anio"):
    f = cst[(cst.anio == anio) & (cst.clave == clave)]
    if f.empty:
        raise SystemExit(f"Falta '{clave}' de {anio} en {COSTES}: ejecuta antes bess_research.comparacion")
    return float(f[col].iloc[0])


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--margenes", nargs="+", type=float, default=[0, 20, 40, 60], help="márgenes m en %%")
M = [m / 100 for m in ap.parse_args().margenes]
if not COSTES.exists():
    raise SystemExit(f"Falta {COSTES}: ejecuta antes bess_research.comparacion")
cst = pd.read_csv(COSTES)
filas = []

# ---- 2030: batería de un tercero con arbitraje que alivia las líneas (híbrido) ----
esc = "baterias_hibrido_arbitraje_2030_anual"
if (results_dir(esc) / "summary.json").exists():
    coste_bat, p_mw = bateria_k(esc)
    arb = -valor(cst, "2030_anual", "baterias_hibrido_arbitraje", "arbitraje_eur_anio") / 1e3
    neto = coste_bat - arb
    evit_sin, obras = lineas_k("sin_actuar_2030_anual")
    # Con Δ pérdidas: refuerzo completo − parte de red del híbrido (su coste de red sin la batería)
    evit_con = (valor(cst, "2030_anual", "refuerzo")
                - valor(cst, "2030_anual", "baterias_hibrido_arbitraje")) / 1e3 + coste_bat
    for crit, evit in (("con Δ pérdidas", evit_con), ("sin Δ pérdidas", evit_sin)):
        m_max = 1 - neto / evit
        for m, txt in [(m, f"{m:.0%}") for m in M] + [(m_max / 2, f"reparto a medias ({m_max / 2:.0%})")]:
            pago = evit * (1 - m)
            filas.append({"año": 2030, "criterio": crit, "proveedor": "batería de un tercero (arbitraje + flexibilidad)",
                          "obra evitada": obras, "corte (k€/año)": round(evit, 1), "margen m": txt,
                          "margen máximo": f"{m_max:.0%}",
                          "pago de la distribuidora": f"{pago:.1f} k€/año ({pago / p_mw:.0f} k€/MW·año)",
                          "ahorro distribuidora (k€/año)": round(evit - pago, 1),
                          "coste neto proveedor (k€/año)": round(neto, 1),
                          "beneficio proveedor (k€/año)": round(pago - neto, 1),
                          "proveedor acepta": "sí" if pago >= neto else "NO"})

# ---- 2050: reducción de demanda (trafos reforzados + flexibilidad en los nudos 5, 8 y 10) ----
casos = []
fx = cst[(cst.anio == "2050_anual") & (cst.clave == "flex_hibrido")]
if not fx.empty:
    mwh = valor(cst, "2050_anual", "flex_hibrido", "flexibilidad_mwh_anio")
    red_sin_pago = valor(cst, "2050_anual", "flex_hibrido") - valor(cst, "2050_anual", "flex_hibrido", "flexibilidad_eur_anio")
    evit = (valor(cst, "2050_anual", "refuerzo") - red_sin_pago) / 1e3
    casos.append((0, "con Δ pérdidas", evit, mwh, lineas_k("sin_actuar_2050_anual")[1], "reducción de demanda"))
# Desplazamiento de la recarga del VE (D32): corte por MWh desplazado, con Δ pérdidas
if not cst[(cst.anio == "2050_anual") & (cst.clave == "flex_ve_hibrido")].empty:
    mwh = valor(cst, "2050_anual", "flex_ve_hibrido", "desplazamiento_ve_mwh_anio")
    corte_mwh = valor(cst, "2050_anual", "flex_ve_hibrido", "flexibilidad_mwh_anio")
    if corte_mwh > 1:
        print(f"AVISO: el desplazamiento del VE no basta: {corte_mwh:.0f} MWh/año de corte a precio de VoLL; "
              "el corte por MWh desplazado no es comparable")
    red_sin_pago = (valor(cst, "2050_anual", "flex_ve_hibrido")
                    - valor(cst, "2050_anual", "flex_ve_hibrido", "flexibilidad_eur_anio"))
    evit = (valor(cst, "2050_anual", "refuerzo") - red_sin_pago) / 1e3
    casos.append((0, "con Δ pérdidas", evit, mwh, lineas_k("sin_actuar_2050_anual")[1],
                  "desplazamiento de la recarga del VE"))
for B, s in ((0, ""), (50, "_B50")):
    evit, obras = lineas_k(f"sin_actuar_2050_anual{s}")
    d = results_dir(f"flex_hibrido_2050_anual_p25{s}")
    if evit is None or not (d / "bess_operation.parquet").exists():
        filas.append({"año": 2050, "criterio": "sin Δ pérdidas", "proveedor": f"reducción de demanda (B = {B} %·h)",
                      "obra evitada": "sin resultados"})
        continue
    casos.append((B, "sin Δ pérdidas", evit, float(pd.read_parquet(d / "bess_operation.parquet").p_flex_mw.sum()), obras,
                  "reducción de demanda"))
for B, crit, evit, mwh, obras, prov in casos:
    corte = evit * 1e3 / mwh
    for m in M:
        filas.append({"año": 2050, "criterio": crit, "proveedor": f"{prov} (B = {B} %·h)",
                      "obra evitada": obras, "corte (k€/año)": round(evit, 1), "margen m": f"{m:.0%}",
                      "margen máximo": "sin dato (coste de oportunidad)",
                      "pago de la distribuidora": f"{corte * (1 - m):.1f} €/MWh × {mwh:.0f} MWh/año",
                      "ahorro distribuidora (k€/año)": round(evit * m, 1)})

df = pd.DataFrame(filas)
out = R / "flexibilidad"; out.mkdir(parents=True, exist_ok=True)
df.to_csv(out / "precio_corte.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60)
print(df.to_string(index=False))
print("\nm = 0 % es el precio de corte. Criterio vigente: con Δ pérdidas. Tabla en", out / "precio_corte.csv")
