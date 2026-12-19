"""Artículo 2 · revisión EPSR: B3 (m frente a θ), B4 (normalización) y B9 (valores no condicionados).

Solo lee resultados ya guardados (sin simular):
  results/articulo2/mc_2030_sorteos.csv                 bloques independientes
  results/articulo2/mc_2030_sorteos_agrresve_uno.csv    un agregador común (residencial + VE)
  results/articulo2/trayectoria.csv                     trayectoria (medianas por año)
Uso: python scripts/articulo2/a2_revision_b3b4.py
Salidas: results/articulo2/rev_b3_theta.csv, rev_b4_coste.csv, rev_b4_escala.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

D = Path("results/articulo2")
TECHO, V30 = 46.1, 0.1196               # subasta de 2030 (k€/año, MW)
R_FIRME = TECHO / V30                    # k€/MW firme·año
C_RES = (16.9, 37.6)                     # rango del coste residencial (k€/MW·año), u_coste_res ∈ [0, 1]
pd.set_option("display.width", 160)


def leer(nombre, caso):
    d = pd.read_csv(D / nombre)
    d["caso"] = caso
    d["m_inc"] = d.m.where(d.resuelve.astype(bool), 0.0)   # sin cubrir → se refuerza, ahorro 0
    return d


def q05(x):
    return x.quantile(0.05)


def main():
    s = pd.concat([leer("mc_2030_sorteos.csv", "independientes"),
                   leer("mc_2030_sorteos_agrresve_uno.csv", "un_agregador")])

    # B3 · m frente a θ (θ ~ U(0, 1), así que θ = 1 ya está dentro: el último tramo es el caso peor)
    s["theta_tramo"] = pd.cut(s.theta, [0, .2, .4, .6, .8, 1.0], include_lowest=True)
    sel = s[s.N_demanda.isin([2, 3, 4, 5, 6]) & s.resuelve.astype(bool)]
    b3 = (sel.groupby(["caso", "con_bateria", "regla", "N_demanda", "theta_tramo"], observed=True).m
             .agg(["median", q05, "count"]).round(3).reset_index())
    b3.to_csv(D / "rev_b3_theta.csv", index=False)
    print("B3) m mediana por tramo de θ (sin batería; filas N, columnas θ):")
    for caso in ("independientes", "un_agregador"):
        for regla in ("pay_as_bid", "uniforme"):
            t = b3[(b3.caso == caso) & (b3.regla == regla) & (~b3.con_bateria.astype(bool))]
            print(f"\n  {caso} · {regla}")
            print(t.pivot(index="N_demanda", columns="theta_tramo", values="median").to_string())
    # comprobación de la forma cerrada m ≈ (1 − θ)(1 − c/R) con un solo pivotal (N = 2, sin batería)
    n2 = s[(s.N_demanda == 2) & s.resuelve.astype(bool) & ~s.con_bateria.astype(bool) & (s.caso == "independientes")]
    c_res = C_RES[0] + n2.u_coste_res * (C_RES[1] - C_RES[0])
    aprox = (1 - n2.theta) * (1 - c_res / R_FIRME)
    print(f"\n  N = 2: |m − (1−θ)(1−c/R)| mediana = {np.median(np.abs(n2.m - aprox)):.3f}")

    # B4 · normalización por coste: m frente a c_res/R (mercado líquido, N ≥ 6, independientes)
    liq = s[(s.N_demanda >= 6) & (s.caso == "independientes") & s.resuelve.astype(bool) & ~s.con_bateria.astype(bool)].copy()
    liq["c_R"] = (C_RES[0] + liq.u_coste_res * (C_RES[1] - C_RES[0])) / R_FIRME
    liq["c_R_tramo"] = pd.qcut(liq.c_R, 5)
    b4c = liq.groupby(["regla", "c_R_tramo"], observed=True).agg(c_R=("c_R", "mean"), m=("m", "median")).reset_index()
    b4c["1_menos_cR"] = 1 - b4c.c_R
    b4c.round(3).to_csv(D / "rev_b4_coste.csv", index=False)
    print("\nB4a) Mercado líquido: m frente a c_res/R (y la cota 1 − c/R):")
    print(b4c.round(3).to_string(index=False))

    # B4 · normalización por escala: V / flexibilidad firme disponible a lo largo de la trayectoria
    tr = pd.read_csv(D / "trayectoria.csv")
    tr = tr[(tr.anio <= 2037) & ~tr.con_bateria.astype(bool)].copy()
    tr["V_sobre_flex"] = tr.V_mw / tr.firme_dr_mediana_mw
    tr["R_firme"] = tr.reserva_keur / tr.V_mw
    tr["m_inc"] = tr.m_mediana.fillna(0) * tr.p_cubre          # aprox. de E[m] con m = 0 si no se cubre
    b4e = tr[["anio", "regla", "V_mw", "V_sobre_flex", "R_firme", "p_cubre", "m_mediana", "m_inc"]].round(3)
    b4e.to_csv(D / "rev_b4_escala.csv", index=False)
    print("\nB4b) Escala: m y P(cubre) frente a V / flexibilidad firme disponible (sin batería):")
    print(b4e.pivot(index=["anio", "V_mw", "V_sobre_flex", "p_cubre"], columns="regla",
                    values=["m_mediana", "m_inc"]).to_string())

    # B9 · 2030: condicionado frente a no condicionado (m = 0 si no se cubre)
    b9 = (s[s.N_demanda.isin([1, 2, 3, 4, 5, 6, 8, 12])]
          .groupby(["caso", "con_bateria", "regla", "N_demanda"])
          .agg(p_cubre=("resuelve", "mean"),
               m_cond=("m", "median"), m_inc_media=("m_inc", "mean"), m_inc_p05=("m_inc", q05))
          .round(3).reset_index())
    b9.to_csv(D / "rev_b9_incondicional.csv", index=False)
    print("\nB9) 2030, sin batería: m condicionado (mediana) frente a E[m] no condicionado:")
    t = b9[~b9.con_bateria.astype(bool)]
    print(t.pivot(index="N_demanda", columns=["caso", "regla"], values=["m_cond", "m_inc_media"]).to_string())


if __name__ == "__main__":
    main()
