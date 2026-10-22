"""Precio techo de la flexibilidad (precio de corte) y reparto del ahorro (m).

Precio techo = coste anual de la obra que la flexibilidad evita: lo máximo que tiene sentido pagar por
ella (equivale al «ceiling price» de la Common Evaluation Methodology británica). Encontrarlo es el
objetivo de los casos híbridos.
Precio pactado = precio techo × (1 − m). m es la parte del ahorro frente al refuerzo que NO se lleva el
proveedor (se la quede la distribuidora o, vía tarifas, los consumidores). Su valor no se fija: lo
determina la competencia entre proveedores (m ≈ 0 con un solo proveedor que cobra hasta el techo; m
alto, hasta m máx., con mucha competencia). Por eso se da como barrido.
"Reparto a medias": el pago queda a mitad de camino entre el coste del proveedor y el techo.

Criterio vigente: con Δ pérdidas (las líneas reforzadas ahorran pérdidas que la flexibilidad no).
- B = 0: coste de red completo de results/comparacion_anual/costes.csv.
- B = 50: el refuerzo y el híbrido tienen los mismos trafos, así que techo = anualidad de las líneas
  evitadas − valor de las pérdidas extra del híbrido (diagnóstico AC del año de los dos casos, valorado
  al precio de mercado de cada hora; se guarda en results/flexibilidad/perdidas_B50.json).
El criterio sin Δ pérdidas se conserva en la tabla solo como contraste.
2030: proveedor = batería de un tercero (híbrido con arbitraje), pago en €/año. m máx. = 1 − coste neto
      del proveedor / techo (por encima, el proveedor no cubre su coste).
2050: proveedor = reducción de demanda aguas abajo, pago en €/MWh. Su coste (de oportunidad) no se
      conoce: no hay m máx.
Uso (raíz del repo): python scripts/analisis/precio_corte.py [--margenes 0 20 40 60] [--recalcular]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from bess_research.config import load_scenario, results_dir
from bess_research.costes import crf

R = Path("results")
COSTES = R / "comparacion_anual" / "costes.csv"
SALIDA = R / "flexibilidad"
M_COL = "m (ahorro que no va al proveedor)"
RED_B50 = "networks/2050/sensibilidades/cigre_mv_2050_refuerzo_B50"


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
    sc = load_scenario(esc); c = sc["costs"]; dt = float(sc["time"]["timestep_hours"])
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


def perdidas_b50(recalcular: bool) -> dict:
    """Pérdidas del año (MWh y € a precio de mercado) del refuerzo y del híbrido con B = 50."""
    cache = SALIDA / "perdidas_B50.json"
    if cache.is_file() and not recalcular:
        return json.loads(cache.read_text(encoding="utf-8"))
    from bess_research.comparacion.datos import load_battery_results
    from bess_research.diagnostico import diagnose
    from bess_research.network import build_profiles

    ref = load_scenario("sin_actuar_2050_anual_B50")
    ref["network"]["folder"] = RED_B50                      # demanda de 2050 sobre la red reforzada con B = 50
    flex = load_scenario("flex_hibrido_2050_anual_p25_B50")
    precio = build_profiles(ref).price_eur_mwh.to_numpy()   # precio de mercado, como en la comparación
    out = {}
    for clave, sc, op in (("refuerzo", ref, None),
                          ("flex_hibrido", flex, load_battery_results("", "flex_hibrido_2050_anual_p25_B50")[1])):
        print(f"  diagnóstico AC de {clave} (B = 50)...", flush=True)
        h = diagnose(sc, None, operation=op)["horas"]
        dt = float(sc["time"]["timestep_hours"])
        out[clave] = {"mwh": float(h.perdidas_mw.sum() * dt),
                      "eur": float((precio * h.perdidas_mw.to_numpy() * dt).sum())}
    SALIDA.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--margenes", nargs="+", type=float, default=[0, 20, 40, 60], help="valores de m en %%")
    ap.add_argument("--recalcular", action="store_true", help="repite el diagnóstico de las pérdidas con B = 50")
    args = ap.parse_args()
    M = [m / 100 for m in args.margenes]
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
                filas.append({"año": 2030, "criterio": crit, "B (%·h)": 0,
                              "proveedor": "batería de un tercero (arbitraje + flexibilidad)",
                              "obra evitada": obras, "precio techo (k€/año)": round(evit, 1),
                              "precio techo (€/MWh)": np.nan, M_COL: txt, "m máx.": f"{m_max:.0%}",
                              "pago al proveedor": f"{pago:.1f} k€/año ({pago / p_mw:.0f} k€/MW·año)",
                              "ahorro que no va al proveedor (k€/año)": round(evit - pago, 1),
                              "coste neto proveedor (k€/año)": round(neto, 1),
                              "beneficio proveedor (k€/año)": round(pago - neto, 1),
                              "proveedor acepta": "sí" if pago >= neto else "NO"})

    # ---- 2050: reducción de demanda aguas abajo de las líneas 1-2 y 2-3 ----
    casos = []        # (B, criterio, techo k€/año, MWh, obras, proveedor)
    mwh0 = valor(cst, "2050_anual", "flex_hibrido", "flexibilidad_mwh_anio")
    red_sin_pago = valor(cst, "2050_anual", "flex_hibrido") - valor(cst, "2050_anual", "flex_hibrido", "flexibilidad_eur_anio")
    obras0 = lineas_k("sin_actuar_2050_anual")[1]
    casos.append((0, "con Δ pérdidas", (valor(cst, "2050_anual", "refuerzo") - red_sin_pago) / 1e3, mwh0, obras0,
                  "reducción de demanda"))
    evit0_sin = lineas_k("sin_actuar_2050_anual")[0]
    casos.append((0, "sin Δ pérdidas", evit0_sin, mwh0, obras0, "reducción de demanda"))

    evit50_sin, obras50 = lineas_k("sin_actuar_2050_anual_B50")
    d50 = results_dir("flex_hibrido_2050_anual_p25_B50")
    if evit50_sin is not None and (d50 / "bess_operation.parquet").exists():
        op = pd.read_parquet(d50 / "bess_operation.parquet")
        col = "p_curtail_mw" if "p_curtail_mw" in op else "p_flex_mw"
        mwh50 = float(op[col].sum())
        p = perdidas_b50(args.recalcular)
        extra = (p["flex_hibrido"]["eur"] - p["refuerzo"]["eur"]) / 1e3
        print(f"B = 50: pérdidas refuerzo {p['refuerzo']['mwh']:.0f} MWh, híbrido {p['flex_hibrido']['mwh']:.0f} MWh "
              f"(el híbrido pierde {extra:.1f} k€/año más)")
        casos.append((50, "con Δ pérdidas", evit50_sin - extra, mwh50, obras50, "reducción de demanda"))
        casos.append((50, "sin Δ pérdidas", evit50_sin, mwh50, obras50, "reducción de demanda"))

    # Desplazamiento de la recarga del VE (D32, anexo): techo por MWh desplazado, con Δ pérdidas
    if not cst[(cst.anio == "2050_anual") & (cst.clave == "flex_ve_hibrido")].empty:
        mwh = valor(cst, "2050_anual", "flex_ve_hibrido", "desplazamiento_ve_mwh_anio")
        red = valor(cst, "2050_anual", "flex_ve_hibrido") - valor(cst, "2050_anual", "flex_ve_hibrido", "flexibilidad_eur_anio")
        casos.append((0, "con Δ pérdidas", (valor(cst, "2050_anual", "refuerzo") - red) / 1e3, mwh, obras0,
                      "desplazamiento de la recarga del VE"))

    for B, crit, evit, mwh, obras, prov in casos:
        techo = evit * 1e3 / mwh
        for m in M:
            filas.append({"año": 2050, "criterio": crit, "B (%·h)": B, "proveedor": prov,
                          "obra evitada": obras, "precio techo (k€/año)": round(evit, 1),
                          "precio techo (€/MWh)": round(techo, 1), M_COL: f"{m:.0%}",
                          "m máx.": "sin dato (coste de oportunidad)",
                          "pago al proveedor": f"{techo * (1 - m):.1f} €/MWh × {mwh:.0f} MWh/año",
                          "ahorro que no va al proveedor (k€/año)": round(evit * m, 1)})

    df = pd.DataFrame(filas)
    SALIDA.mkdir(parents=True, exist_ok=True)
    df.to_csv(SALIDA / "precio_corte.csv", index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 50)
    vig = df[(df.criterio == "con Δ pérdidas") & (df[M_COL] == "0%")]
    print("\nPrecio techo (criterio vigente, con Δ pérdidas):")
    print(vig[["año", "B (%·h)", "proveedor", "obra evitada", "precio techo (k€/año)", "precio techo (€/MWh)"]]
          .to_string(index=False))
    print(f"\nTabla completa (todos los m y el contraste sin Δ pérdidas) en {SALIDA / 'precio_corte.csv'}")


if __name__ == "__main__":
    main()
