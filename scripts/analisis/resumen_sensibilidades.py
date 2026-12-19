"""Resumen de las sensibilidades (B, VE libre, margen, demanda C/I 2050) con un mismo criterio de costes.

Coste anual para la red, sin Δ pérdidas ni arbitraje (eso lo calcula comparacion.py):
- refuerzo: anual_eur de la repotenciación (anualidad a 40 años + O&M);
- baterías: capex × (FRC a 15 años + O&M) + degradación;
- híbrido: trafos de la repotenciación base de su año + baterías.
Uso: python scripts/analisis/resumen_sensibilidades.py  → tabla en pantalla y results/sensibilidades/resumen.csv
"""
from bess_research.config import results_dir
import json
from pathlib import Path

import pandas as pd

from bess_research.config import load_scenario
from bess_research.costes import crf

R, C = Path("results"), Path("config/scenarios")


def refuerzo(esc):
    f = results_dir(esc) / "repotenciacion" / "acciones.csv"
    if not f.exists():
        return None
    a = pd.read_csv(f)
    obras = ", ".join(f"{r.nombre}: {r.despues}" for r in a.itertuples()) or "ninguna"
    return {"instalacion": obras, "coste_k€": a["anual_eur"].sum() / 1e3, "carga_max_%": None, "violaciones": 0}


def trafos(esc):
    a = pd.read_csv(results_dir(esc) / "repotenciacion" / "acciones.csv")
    tr = a[a["tipo"].astype(str).str.startswith("trafo")]
    return tr["anual_eur"].sum() / 1e3, ", ".join(f"{r.nombre}: {r.despues}" for r in tr.itertuples())


def baterias(esc, trafos_de=None):
    d = results_dir(esc)
    if not (d / "summary.json").exists():
        return None
    sc = load_scenario(C / f"{esc}.yaml"); c = sc["costs"]; dt = float(sc["time"]["timestep_hours"])
    j = json.load(open(d / "summary.json")); op = pd.read_parquet(d / "bess_operation.parquet")
    capex = sum(c["capex_energy_eur_per_mwh"] * i["e_n_mwh"] + c["capex_power_eur_per_mw"] * i["p_n_mw"]
                + c["capex_fixed_eur_per_site"] for i in j["installed"])
    degr = op.p_discharge_mw.sum() * dt * c["degradation_eur_per_mwh"]
    coste = (capex * (crf(c["discount_rate"], c["lifetime_years"]) + c["om_pct_capex_year"]) + degr) / 1e3
    inst = ", ".join(f"nudo {i['bus']}: {i['p_n_mw']:.2f} MW / {i['e_n_mwh']:.2f} MWh" for i in j["installed"]) or "sin batería"
    if trafos_de:
        t_k, t_txt = trafos(trafos_de)
        coste += t_k
        inst = f"{t_txt} + {inst}"
    a = j["ac"]["con_bess"]
    return {"instalacion": inst, "coste_k€": coste,
            "carga_max_%": max(a["max_line_loading_pct"], a["max_trafo_loading_pct"]),
            "violaciones": a["loading_violations"]}


filas = []


def fila(grupo, variante, alternativa, res):
    filas.append({"grupo": grupo, "variante": variante, "alternativa": alternativa,
                  **(res or {"instalacion": "sin resultados"})})


for B in (0, 10, 25, 50):
    s = f"_B{B}" if B else ""
    fila("B 2030", f"B = {B} %·h", "Refuerzo", refuerzo(f"sin_actuar_2030_anual{s}"))
    fila("B 2030", f"B = {B} %·h", "Baterías", baterias(f"baterias_plano_2030_anual{s}"))
    fila("B 2030", f"B = {B} %·h", "Híbrido", baterias(f"baterias_hibrido_2030_anual{s}", trafos_de="sin_actuar_2030_anual"))
for v, s in (("base (27/53/20)", ""), ("100 % libre", "_ve_libre")):
    fila("VE 2030", v, "Refuerzo", refuerzo(f"sin_actuar_2030_anual{s}"))
    fila("VE 2030", v, "Baterías", baterias(f"baterias_plano_2030_anual{s}"))
for v, s in (("solo donde hace falta", ""), ("en todos los elementos", "_margen_total")):
    fila("Margen 2030", v, "Baterías", baterias(f"baterias_plano_2030_anual{s}"))
for v, s in (("C/I +25 %", ""), ("C/I +60 %", "_ci160")):
    fila("Demanda 2050", v, "Refuerzo", refuerzo(f"sin_actuar_2050_anual{s}"))
for B in (0, 10, 25, 50):
    s = f"_B{B}" if B else ""
    fila("B 2050", f"B = {B} %·h", "Refuerzo", refuerzo(f"sin_actuar_2050_anual{s}"))

df = pd.DataFrame(filas)
df["coste_k€"] = df["coste_k€"].round(1)
out = R / "sensibilidades"
out.mkdir(parents=True, exist_ok=True)
df.to_csv(out / "resumen.csv", index=False)
pd.set_option("display.max_colwidth", 70)
pd.set_option("display.width", 220)
print(df.to_string(index=False))
print(f"\nCoste para la red, sin Δ pérdidas ni arbitraje. Tabla en {out / 'resumen.csv'}")
