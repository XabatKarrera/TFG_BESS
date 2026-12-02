"""Artículo 2 · precio de reserva por año a partir del valor de aplazar el refuerzo de las líneas 1-2 y 2-3.

Valor de aplazar un año (t → t+1) la obra de las líneas, en k€ del año t (€ de 2025, términos reales):

    R(t) = I · r/(1 + r)  +  O&M  −  ΔP(t)

    I, O&M : cable nuevo HEPRZ1 12/20 kV 1×150 Al en 1-2 y 2-3 (acciones.csv del refuerzo, ya con IPC)
    r      : tasa de B6 (van.json)
    ΔP(t)  : sobrecoste de pérdidas por no reforzar las líneas (van.json, dl_lineas; lineal 2030→2050)

Comprobación: con la anualidad (CRF a 40 años) en lugar de r/(1+r) se recupera el techo estático de 2030
del Artículo 1 (75,46 k€/año, B8) con una tolerancia de 2 k€/año. Ligero (segundos). Uso:
    nice -n 19 python scripts/articulo2/a2_reserva_van.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- parámetros
VAN_JSON = Path("results/revision/B6/van.json")
NECESIDAD = Path("results/articulo2/necesidad_red_2030.csv")
LINEAS = ("Line 2-3",)                  # con la poda (Art. 1, efde391) en 2030 solo se refuerza la 2-3
TECHO_ESTATICO_2030 = 46.1             # k€/año (B8 tras la poda, commit 52cc92d)
TOL_KEUR = 2.0
ANIOS = range(2026, 2051)
SALIDA = Path("results/articulo2/reserva_van.csv")


def buscar_acciones() -> Path:
    pref = Path("results/2050/sin_actuar_2050_anual/repotenciacion/acciones.csv")   # el mismo que usa B6 (A50)
    if pref.exists() and set(LINEAS) <= set(pd.read_csv(pref).nombre):
        return pref
    print(f"AVISO: no uso {pref}; busco otro acciones.csv")
    cands = [p for p in Path("results").rglob("acciones.csv")
             if "IPC/antes" not in str(p) and "refuerzo" in str(p) and "sensibilidades" not in str(p)]
    cands = [p for p in cands if set(LINEAS) <= set(pd.read_csv(p).nombre)]   # el plan antiguo trae las dos
    if not cands:
        sys.exit(f"No encuentro un acciones.csv (posterior al IPC) del refuerzo con las líneas {LINEAS}")
    pref = Path("results/2050/sin_actuar_2050_anual/repotenciacion/acciones.csv")   # el mismo que usa B6 (A50)
    if pref in cands:
        return pref
    cands.sort(key=lambda p: ("2050" not in str(p), str(p)))
    return cands[0]


def main() -> None:
    global LINEAS
    ap = argparse.ArgumentParser()
    ap.add_argument("--lineas", nargs="+", default=list(LINEAS),
                    help='líneas cuyo refuerzo se aplaza; con la poda del Artículo 1 (17-11): --lineas "Line 2-3"')
    LINEAS = tuple(ap.parse_args().lineas)
    print(f"Líneas aplazadas: {', '.join(LINEAS)}")
    vj = json.loads(VAN_JSON.read_text())
    r, vida = float(vj["tasa"]), int(vj["vida_red"])
    dl = {int(k): -float(v) / 1e3 for k, v in vj["dl_lineas"].items()}   # k€/año de pérdidas extra sin reforzar
    fa = buscar_acciones()
    a = pd.read_csv(fa).set_index("nombre").loc[list(LINEAS)]
    I = float(a.capex_eur.sum()) / 1e3
    om = float(a.om_eur_year.sum()) / 1e3
    crf = r * (1 + r) ** vida / ((1 + r) ** vida - 1)
    t0, t1 = min(dl), max(dl)
    dP = {t: dl[t0] + (dl[t1] - dl[t0]) * (t - t0) / (t1 - t0) for t in ANIOS}
    filas = [{"anio": t, "I_lineas_keur": I, "valor_aplazar_keur": I * r / (1 + r), "om_keur": om,
              "dperdidas_keur": dP[t], "reserva_keur": I * r / (1 + r) + om - dP[t],
              "techo_anualidad_keur": I * crf + om - dP[t]} for t in ANIOS]
    out = pd.DataFrame(filas)
    nd = pd.read_csv(NECESIDAD)
    V = float(nd.need_mw.max())
    out["reserva_2030_keur_mw_firme"] = np.where(out.anio == 2030, out.reserva_keur / V, np.nan)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    out.round(3).to_csv(SALIDA, index=False)

    r30 = out.set_index("anio").loc[2030]
    print(f"acciones: {fa}")
    print(f"r = {r:.4f}, vida = {vida} años, CRF = {crf:.4f}, r/(1+r) = {r / (1 + r):.4f}")
    print(f"{' + '.join(LINEAS)}: I = {I:.1f} k€, O&M = {om:.2f} k€/año; ΔP(2030) = {dl[t0]:.2f}, ΔP(2050) = {dl[t1]:.2f} k€/año")
    print(out[out.anio.isin([2026, 2029, 2030, 2035, 2040, 2045, 2050])]
          [["anio", "valor_aplazar_keur", "om_keur", "dperdidas_keur", "reserva_keur", "techo_anualidad_keur"]]
          .round(1).to_string(index=False))
    ok = abs(r30.techo_anualidad_keur - TECHO_ESTATICO_2030) <= TOL_KEUR
    print(f"\nComprobación 2030 con anualidad: {r30.techo_anualidad_keur:.2f} frente a {TECHO_ESTATICO_2030} (B8) → "
          f"{'OK' if ok else 'REVISAR'}")
    print(f"Reserva con VAN en 2030: {r30.reserva_keur:.2f} k€/año = {r30.reserva_keur / V:.0f} k€/MW firme·año "
          f"(V = {V:.3f} MW) · escrito {SALIDA}")


if __name__ == "__main__":
    main()
