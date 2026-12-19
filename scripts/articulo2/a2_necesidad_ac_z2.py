"""Artículo 2 · SEGAN (H2): necesidad AC hora a hora de la zona 2 (12-13 y 13-14, variante repartida).

Como a2_necesidad_ac.py, pero con dos restricciones encadenadas: para cada hora candidata (carga lineal de
12-13 o 13-14 ≥ límite − 2 puntos) se busca por bisección el recorte total, repartido por demanda entre los
nudos de la zona, que deja la MAYOR de las dos cargas en el límite. Red del año t interpolada hora a hora
entre los escenarios _rep (2025 → 2030 → 2050), T0-1 a 31,5 MVA.
Salida (se añade año a año; --reanudar salta los hechos): results/articulo2/necesidad_ac_z2.csv
    anio, hora, L_lin, L_ac, V_lin, V_ac, vmin_pu, L1213_tras, L1314_tras
Requiere antes a2_zona2_preparar.py (sensibilidad s). PESADO: de noche. Prueba corta:
    nice -n 19 python scripts/articulo2/a2_necesidad_ac_z2.py --anios 2035 --max-horas 3
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_zona2 as Z  # noqa: E402
import a2_necesidad_ac as A  # noqa: E402
import bess_research.network as N  # noqa: E402

MARGEN_CAND = 2.0


def v_ac2(n0, zona, lA, lB, lim, xmax=4.0, it=14):
    a0, b0, vmin0 = A.correr(n0, None, lA, lB)
    if max(a0, b0) <= lim:
        return max(a0, b0), 0.0, vmin0, a0, b0, 0
    a1, b1, _ = A.correr(n0, A.reparto(n0, zona, 0.05), lA, lB)
    if max(a1, b1) >= max(a0, b0):      # flujo inverso: recortar demanda no alivia
        return max(a0, b0), 0.0, vmin0, a0, b0, 1
    lo, hi = 0.0, xmax
    for _ in range(it):
        mid = (lo + hi) / 2
        a, b, _ = A.correr(n0, A.reparto(n0, zona, mid), lA, lB)
        lo, hi = (mid, hi) if max(a, b) > lim else (lo, mid)
    a, b, vmin = A.correr(n0, A.reparto(n0, zona, hi), lA, lB)
    return max(a0, b0), hi, vmin, a, b, (2 if hi >= xmax - 1e-6 else 0)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--anios", default="2029-2037")
    ap.add_argument("--limite", type=float, default=80.0)
    ap.add_argument("--max-horas", type=int, default=None)
    ap.add_argument("--reanudar", action="store_true")
    a = ap.parse_args()
    anios = (list(range(int(a.anios.split("-")[0]), int(a.anios.split("-")[1]) + 1)) if "-" in a.anios
             else [int(x) for x in a.anios.split(",")])
    if not Z.PARAM_Z2.exists():
        sys.exit(f"Falta {Z.PARAM_Z2}: ejecuta antes a2_zona2_preparar.py")
    s = float(json.loads(Z.PARAM_Z2.read_text())["s_pct_mw"])
    SAL = Z.NEC_AC_Z2 if not a.max_horas else Z.NEC_AC_Z2.with_name("necesidad_ac_z2_prueba.csv")
    hechos = set(pd.read_csv(SAL).anio) if (a.reanudar and SAL.exists()) else set()
    ser, K = Z.series_z2(), Z.factor_K()
    redes = {k: A.preparar(p, 31.5) for k, p in Z.ESC_Z2.items()}
    zona = Z.nudos_zona(redes[2030][0])
    n_ref = N.network_at(*redes[2030], 0)
    lA, lB = (A.linea(n_ref, *tr) for tr in Z.TRAMOS)
    print(f"Zona 2: nudos {zona} · s = {s:.2f} %/MW · K = {K:.4f}")
    for t in anios:
        if t in hechos:
            print(f"{t}: ya hecho, lo salto"); continue
        t0 = time.time()
        Llin = K * Z.interp(ser, t).to_numpy().max(axis=1)
        cand = np.flatnonzero(Llin >= a.limite - MARGEN_CAND)
        if a.max_horas:
            cand = cand[np.argsort(-Llin[cand])][:a.max_horas]
        filas = []
        for h in cand:
            n0 = A.red_hora(redes, t, int(h))
            L0, V, vmin, La, Lb, inv = v_ac2(n0, zona, lA, lB, a.limite)
            filas.append({"anio": t, "hora": int(h), "L_lin": Llin[h], "L_ac": L0,
                          "V_lin": max(0.0, (Llin[h] - a.limite) / s), "V_ac": V, "vmin_pu": vmin,
                          "L1213_tras": La, "L1314_tras": Lb, "inversa": inv})
        df = pd.DataFrame(filas, columns=["anio", "hora", "L_lin", "L_ac", "V_lin", "V_ac", "vmin_pu",
                                          "L1213_tras", "L1314_tras", "inversa"])
        df.round(5).to_csv(SAL, mode="a", header=not SAL.exists(), index=False)
        nec = df[df.V_ac > 0]
        print(f"{t}: {len(cand)} horas candidatas, {len(nec)} con necesidad AC · V_ac máx "
              f"{nec.V_ac.max() if len(nec) else 0:.3f} MW (lineal {df.V_lin.max() if len(df) else 0:.3f}) · "
              f"{time.time() - t0:.0f} s")
    print(f"Escrito {SAL}")


if __name__ == "__main__":
    main()
