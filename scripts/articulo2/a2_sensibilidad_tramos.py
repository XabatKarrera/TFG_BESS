"""Artículo 2 – sensibilidad de m por tramos de N (sin volver a simular).

Lee results/articulo2/mc_2030_sorteos.csv, que escribe a2_montecarlo.py y que lleva un registro por
sorteo × N × batería × regla con los parámetros sorteados, y calcula:

  1. Spearman de m con cada parámetro, por tramo de N, solo con los sorteos que se cubren;
  2. el efecto de la batería sorteo a sorteo, Δm = m(con batería) − m(sin batería), comparando
     el mismo sorteo con el mismo N y la misma regla. Un sorteo que solo se cubre con la batería
     cuenta como m(sin batería) = 0, porque sin ella la distribuidora refuerza y no ahorra nada.

Salidas: results/articulo2/mc_2030_sens_tramos.csv y results/articulo2/mc_2030_efecto_bateria.csv.
Uso desde la raíz del repo:
    python scripts/articulo2/a2_sensibilidad_tramos.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ENT = Path("results/articulo2/mc_2030_sorteos.csv")
SAL_SENS = Path("results/articulo2/mc_2030_sens_tramos.csv")
SAL_BAT = Path("results/articulo2/mc_2030_efecto_bateria.csv")

# Tramos de N: escasez (cubre a veces), liquidez intermedia (donde importan la regla y la batería),
# mercado líquido.
TRAMOS = {"N=2": (2, 2), "N=3-5": (3, 5), "N>=6": (6, 99)}
NO_PARAM = {"sorteo", "con_bateria", "N_demanda", "regla", "resuelve", "pago_keur", "m", "n_pivotales", "n_agentes"}
MIN_SORTEOS = 50     # por debajo de esto no se calcula la correlación


def tramo(n: int) -> str | None:
    for k, (a, b) in TRAMOS.items():
        if a <= n <= b:
            return k
    return None


def main() -> None:
    global ENT, SAL_SENS, SAL_BAT
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--sufijo", default="", help="sufijo de la sensibilidad, p. ej. _resmin8.1")
    suf = ap.parse_args().sufijo
    if suf:
        ENT, SAL_SENS, SAL_BAT = (x.with_name(x.stem + suf + x.suffix) for x in (ENT, SAL_SENS, SAL_BAT))
    L = pd.read_csv(ENT)
    L["resuelve"] = L["resuelve"].astype(str).str.lower().isin(("true", "1"))
    L["con_bateria"] = L["con_bateria"].astype(str).str.lower().isin(("true", "1"))
    L["tramo"] = L["N_demanda"].map(tramo)
    L = L[L.tramo.notna()]
    params = [c for c in L.columns if c not in NO_PARAM | {"tramo"}]

    # 1. Spearman por tramo
    filas = []
    for (tr, cb, regla), G in L[L.resuelve].groupby(["tramo", "con_bateria", "regla"]):
        if len(G) < MIN_SORTEOS:
            continue
        for k in params:
            if G[k].nunique() > 1:
                filas.append({"tramo": tr, "con_bateria": cb, "regla": regla, "parametro": k,
                              "n": len(G), "spearman_m": G[k].rank().corr(G.m.rank())})
    S = pd.DataFrame(filas)
    SAL_SENS.parent.mkdir(parents=True, exist_ok=True)
    S.round(3).to_csv(SAL_SENS, index=False)

    # 2. Efecto de la batería, sorteo a sorteo
    clave = ["sorteo", "N_demanda", "regla"]
    A = L[~L.con_bateria].set_index(clave)
    B = L[L.con_bateria].set_index(clave)
    D = B[["m", "resuelve", "tramo"]].join(A[["m", "resuelve"]], rsuffix="_sin", how="inner")
    D["m_sin0"] = np.where(D.resuelve_sin, D.m_sin, 0.0)
    D["m_con0"] = np.where(D.resuelve, D.m, 0.0)
    D["dm"] = D.m_con0 - D.m_sin0
    D["solo_con_bat"] = D.resuelve & ~D.resuelve_sin
    E = (D.reset_index().groupby(["N_demanda", "regla"])
         .agg(dm_media=("dm", "mean"), dm_p05=("dm", lambda x: x.quantile(0.05)),
              dm_p50=("dm", "median"), dm_p95=("dm", lambda x: x.quantile(0.95)),
              p_solo_con_bat=("solo_con_bat", "mean"), p_dm_neg=("dm", lambda x: (x < -1e-6).mean()))
         .reset_index())
    E.round(3).to_csv(SAL_BAT, index=False)

    pd.set_option("display.width", 200)
    for tr in TRAMOS:
        t = S[S.tramo == tr]
        if t.empty:
            continue
        print(f"\nSpearman de m, {tr} (solo los sorteos que se cubren):")
        piv = t.pivot_table(index="parametro", columns=["con_bateria", "regla"], values="spearman_m")
        ns = t.groupby(["con_bateria", "regla"]).n.first()
        piv = piv.reindex(piv.abs().max(axis=1).sort_values(ascending=False).index)
        print("  n:", ", ".join(f"{cb}/{rg}={int(v)}" for (cb, rg), v in ns.items()))
        print(piv.round(2).to_string())
    print("\nEfecto de la batería (Δm = m con − m sin, mismo sorteo; sin cubrir = 0):")
    print(E[E.N_demanda <= 6].round(2).to_string(index=False))
    print(f"\nEscrito {SAL_SENS} y {SAL_BAT}")


if __name__ == "__main__":
    main()
