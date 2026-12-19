"""Artículo 2 · revisión EPSR (2.ª ronda, R2-M2): ¿qué reserva le conviene publicar a la distribuidora?

Subasta de 2030 (mismos sorteos que a2_montecarlo.py). La distribuidora valora el aplazamiento en R = R(2030)
(reserva_van.csv), pero publica λ·R con λ ∈ [0,10; 1]. Los oferentes pujan contra λ·R (los pivotales hasta
λ·R). Si no se cubre, la distribuidora pierde el ahorro del año y, además, φ·R por tener que actuar deprisa
(φ = 0, 0,5, 1: refuerzo adelantado, medidas de emergencia).
    ahorro esperado(λ) = P(cubre)·E[R − pago | cubre] − (1 − P(cubre))·φ·R ;   m_esp = ahorro/R
    λ* = argmax.  Casos: bloques independientes (N = 2…6, 12) y un agregador (RES+VE, N = 6, 12);
    θ ~ U(0,1) y θ = 1; con y sin batería; pay-as-bid y uniforme.
Salida: results/articulo2/rev_reserva_optima.csv (una fila por caso × λ) y _resumen.csv (λ* por caso y φ).
Medio (≈ 15–30 min con --n 2000). Uso: nice -n 19 python scripts/articulo2/a2_reserva_optima.py --n 2000
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_montecarlo as MC  # noqa: E402
import a2_subasta as S  # noqa: E402

OUT = Path("results/articulo2")
LAMBDAS = np.round(np.arange(0.10, 1.0001, 0.05), 2)
CASOS = [("indep", n) for n in (2, 3, 4, 5, 6, 12)] + [("agregador", n) for n in (6, 12)]
FIS = (0.0, 0.5, 1.0)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2000)
    a = ap.parse_args()
    R = float(pd.read_csv(OUT / "reserva_van.csv").set_index("anio").reserva_keur.loc[2030])
    d = MC.Datos()
    V = d.V
    P = MC.sortear(np.random.default_rng(MC.SEMILLA), a.n)
    print(f"R(2030) = {R:.2f} k€/año · V = {V:.3f} MW · {a.n} sorteos · {len(LAMBDAS)} valores de λ")
    filas = []
    for th in ("u", "1"):
        for i, p in P.iterrows():
            if th == "1":
                p = p.copy(); p["theta"] = 1.0
            of = sorted(d.ofertas(p), key=lambda o: -o.firme)
            bat = [d.bateria(p.tasa_bat, p.captura)]
            for caso, n in CASOS:
                MC.AGRUPAR = frozenset({"RES", "VE"}) if caso == "agregador" else frozenset()
                MC.UN_AGREGADOR = caso == "agregador"
                for cb in (False, True):
                    base = of[:n] + (bat if cb else [])
                    for lam in LAMBDAS:
                        techo = lam * R
                        S.TECHO_KEUR = techo                       # p̂ de los no pivotales
                        for rg in ("pay_as_bid", "uniforme"):
                            r = S.liquidar(MC.estrategico(base, V, techo / V, rg, p), V, techo, rg)
                            filas.append((th, caso, n, cb, lam, rg, i, r["resuelve"],
                                          r["pago_keur"] if r["resuelve"] else np.nan))
            if (i + 1) % 250 == 0:
                print(f"  θ={th}: {i + 1}/{a.n}")
    L = pd.DataFrame(filas, columns=["theta", "caso", "N", "con_bateria", "lambda", "regla", "sorteo", "cubre", "pago"])
    g = L.groupby(["theta", "caso", "N", "con_bateria", "regla", "lambda"])
    res = pd.DataFrame({"p_cubre": g.cubre.mean(),
                        "ahorro_cond": g.apply(lambda x: (R - x.pago[x.cubre]).mean())}).reset_index()
    for fi in FIS:
        res[f"m_esp_phi{fi:g}"] = (res.p_cubre * res.ahorro_cond.fillna(0) - (1 - res.p_cubre) * fi * R) / R
    res.round(4).to_csv(OUT / "rev_reserva_optima.csv", index=False)
    resumen = []
    for k, G in res.groupby(["theta", "caso", "N", "con_bateria", "regla"]):
        f = dict(zip(["theta", "caso", "N", "con_bateria", "regla"], k))
        f["m_esp_lambda1_phi0.5"] = float(G.loc[G["lambda"] == 1.0, "m_esp_phi0.5"].iloc[0])
        for fi in FIS:
            c = f"m_esp_phi{fi:g}"
            j = G[c].idxmax()
            f[f"lambda_opt_phi{fi:g}"], f[f"m_opt_phi{fi:g}"], f[f"p_cubre_opt_phi{fi:g}"] = \
                G.loc[j, "lambda"], G.loc[j, c], G.loc[j, "p_cubre"]
        resumen.append(f)
    resumen = pd.DataFrame(resumen)
    resumen.round(3).to_csv(OUT / "rev_reserva_optima_resumen.csv", index=False)
    pd.set_option("display.width", 220)
    print(resumen[["theta", "caso", "N", "con_bateria", "regla", "m_esp_lambda1_phi0.5", "lambda_opt_phi0.5",
                   "m_opt_phi0.5", "p_cubre_opt_phi0.5", "lambda_opt_phi0", "lambda_opt_phi1"]].round(2).to_string(index=False))
    print(f"Escrito {OUT / 'rev_reserva_optima.csv'} y _resumen.csv")


if __name__ == "__main__":
    main()
