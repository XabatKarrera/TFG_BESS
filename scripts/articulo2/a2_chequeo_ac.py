"""Artículo 2 · chequeo técnico de la cartera adjudicada (revisión EPSR: B1, B6, B7).

Tres partes, sin repetir el Monte Carlo:
  A) AC: MW que hay que recortar para dejar la 2-3 en el 80 %, según DÓNDE se recorte
     (todo en un nudo, nudo a nudo, o repartido por demanda), en cada hora de necesidad de 2030
     y en la hora de punta de un año posterior (red escalada hasta V(año)). Compara con s = 19,55 %/MW.
     Recorte a factor de potencia constante (P y Q). Tensión mínima.
  B) Rebote: la energía recortada vuelve entre las 22 y las 24 h (factor 0,5 y 1,0) en las cargas
     residenciales y de VE; carga máxima de la 2-3 en esas horas.
     Duración de los eventos de 2030 (horas seguidas con necesidad).
  C) Firmeza (sin red): entrega aleatoria (Bernoulli por bloque o fracción Beta), correlación ρ
     por cópula gaussiana; sobrecompra k mínima para P(entregado < V) ≤ ε.

Uso desde la raíz del repo:
    nice -n 19 python scripts/articulo2/a2_chequeo_ac.py            # 2030 + 2034
    nice -n 19 python scripts/articulo2/a2_chequeo_ac.py --anio 2033 --solo-firmeza
Salidas en results/articulo2/chequeo_ac_*.csv
"""
from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, beta

sys.path.insert(0, str(Path(__file__).parent))
import bess_research.network as N
from bess_research.config import load_scenario
from a2_proveedores_2030 import asegurar_ve_y_crecimiento, nudos_aguas_abajo, ESCENARIO, NECESIDAD, HORA_PUNTA

OUT = Path("results/articulo2")
S_LIN = 19.55          # %/MW, ajuste lineal del artículo
LIM = 80.0
SN_T01 = 31.5          # T0-1 reforzado desde 2026 (hipótesis común con el Artículo 1)
ULTIMA = {}
ULTIMA = {}            # carga de la 1-2 en la última corrida


# ------------------------------------------------------------------ red
def preparar():
    cfg = load_scenario(ESCENARIO)
    net = N.build_network(cfg)
    prof = N.build_profiles(cfg)
    asegurar_ve_y_crecimiento(net, cfg, prof)
    t01 = net.trafo.index[(net.trafo.hv_bus == 0) & (net.trafo.lv_bus == 1)]
    net.trafo.loc[t01, "sn_mva"] = SN_T01
    l23 = net.line.index[((net.line.from_bus == 2) & (net.line.to_bus == 3)) |
                         ((net.line.from_bus == 3) & (net.line.to_bus == 2))][0]
    return net, prof, l23


def correr(net, prof, t, l23, recorte=None, alpha=1.0):
    """recorte: dict {bus: MW} (positivo = menos carga). alpha escala todas las cargas."""
    n = N.network_at(net, prof, t)
    n = copy.deepcopy(n) if n is net else n
    n.load["p_mw"] *= alpha
    n.load["q_mvar"] *= alpha
    for b, x in (recorte or {}).items():
        sel = n.load.bus == b
        p = n.load.loc[sel, "p_mw"].sum()
        if p > 0:
            f = max(0.0, 1 - x / p)
            n.load.loc[sel, "p_mw"] *= f
            n.load.loc[sel, "q_mvar"] *= f
    N.run_ac(n)
    l12 = n.line.index[((n.line.from_bus == 1) & (n.line.to_bus == 2)) | ((n.line.from_bus == 2) & (n.line.to_bus == 1))]
    ULTIMA["L12"] = float(n.res_line.loc[l12, "loading_percent"].max())
    l12 = n.line.index[((n.line.from_bus == 1) & (n.line.to_bus == 2)) | ((n.line.from_bus == 2) & (n.line.to_bus == 1))]
    ULTIMA["L12"] = float(n.res_line.loc[l12, "loading_percent"].max())
    return float(n.res_line.at[l23, "loading_percent"]), float(n.res_bus.vm_pu.min())


def reparto(net, prof, t, buses, total):
    n = N.network_at(net, prof, t)
    p = n.load[n.load.bus.isin(buses)].groupby("bus").p_mw.sum()
    return {int(b): total * v / p.sum() for b, v in p.items()}


def mw_necesarios(net, prof, t, l23, quien, alpha=1.0, xmax=2.0):
    """Bisección: MW a recortar (con la forma 'quien(total) -> dict') para dejar la 2-3 en LIM."""
    L0, _ = correr(net, prof, t, l23, alpha=alpha)
    if L0 <= LIM:
        return 0.0, L0
    lo, hi = 0.0, xmax
    for _ in range(14):
        mid = (lo + hi) / 2
        L, _ = correr(net, prof, t, l23, quien(mid), alpha)
        lo, hi = (mid, hi) if L > LIM else (lo, mid)
    return hi, L0


def parte_a(net, prof, l23, abajo, horas, alpha, etiqueta):
    filas = []
    for t in horas:
        formas = {"repartido": lambda x, t=t: reparto(net, prof, t, abajo, x)}
        for b in abajo:
            formas[f"nudo_{b}"] = lambda x, b=b: {b: x}
        for nombre, q in formas.items():
            x, L0 = mw_necesarios(net, prof, t, l23, q, alpha)
            _, vmin = correr(net, prof, t, l23, q(x), alpha)
            filas.append({"caso": etiqueta, "hora": t, "forma": nombre, "L0": L0,
                          "V_lineal": (L0 - LIM) / S_LIN, "V_ac": x, "vmin_pu": vmin,
                          "L12_tras": ULTIMA["L12"]})
    df = pd.DataFrame(filas)
    df["error_rel"] = df.V_ac / df.V_lineal.where(df.V_lineal > 0) - 1
    return df


def parte_b(net, prof, l23, abajo, need, alpha, etiqueta):
    n0 = N.network_at(net, prof, 0)
    cat = n0.load.categoria.astype(str).str.lower()
    buses_rv = sorted(set(n0.load.bus[cat.str.contains("resid|ve")]) & set(abajo))
    filas = []
    for dia in sorted({h // 24 for h in np.flatnonzero(need > 0)}):
        e = need[dia * 24:(dia + 1) * 24].sum()          # MWh recortados ese día
        for pb in (0.5, 1.0):
            for h in (22, 23):
                t = dia * 24 + h
                add = reparto(net, prof, t, buses_rv, -pb * e / 2)   # negativo = más carga
                L, vmin = correr(net, prof, t, l23, add, alpha)
                L0, _ = correr(net, prof, t, l23, alpha=alpha)
                filas.append({"caso": etiqueta, "dia": dia, "hora": h, "payback": pb,
                              "energia_mwh": e, "L_sin": L0, "L_rebote": L, "vmin_pu": vmin})
    return pd.DataFrame(filas)


def duraciones(need):
    on = need > 0
    runs, c = [], 0
    for v in on:
        if v:
            c += 1
        elif c:
            runs.append(c); c = 0
    if c:
        runs.append(c)
    return pd.Series(runs).value_counts().sort_index()


# ------------------------------------------------------------------ firmeza
def entrega(n, f, rho, modo, cv, size, rng):
    z = np.sqrt(rho) * rng.standard_normal((size, 1)) + np.sqrt(1 - rho) * rng.standard_normal((size, n))
    u = norm.cdf(z)
    if modo == "bernoulli":
        return (u < f).astype(float)
    a = f * (1 / (cv * cv * f / (1 - f)) - 1) if f < 1 else None   # Beta con media f y cv dado
    b = a * (1 - f) / f
    return beta.ppf(u, a, b)


def parte_c(eps=0.05, size=100_000, seed=2026):
    rng = np.random.default_rng(seed)
    ks = np.round(np.arange(1.0, 3.01, 0.05), 2)
    filas = []
    for modo, cv in (("bernoulli", None), ("beta", 0.15)):
        for f in (0.82, 0.90):
            for n in (1, 2, 3, 5, 10):
                for rho in (0.0, 0.3, 0.6):
                    d = entrega(n, f, rho, modo, cv, size, rng).mean(axis=1) / f   # entregado / firme
                    kmin = next((k for k in ks if (k * d < 1 - 1e-9).mean() <= eps), np.nan)
                    filas.append({"modo": modo, "f": f, "n_bloques": n, "rho": rho,
                                  "p_falla_k1": (d < 1 - 1e-9).mean(), "k_min": kmin})
    return pd.DataFrame(filas)


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--anio", type=int, default=2034, help="año posterior (red escalada hasta V(año))")
    ap.add_argument("--solo-firmeza", action="store_true")
    a = ap.parse_args()

    c = parte_c()
    c.to_csv(OUT / "chequeo_ac_firmeza.csv", index=False)
    print("\nC) Sobrecompra k para P(no cubrir) ≤ 5 %:")
    print(c.pivot_table(index=["modo", "f", "n_bloques"], columns="rho", values="k_min").to_string())
    if a.solo_firmeza:
        return

    net, prof, l23 = preparar()
    abajo = [b for b in nudos_aguas_abajo(net) if b != 2]
    need = pd.read_csv(NECESIDAD).need_mw.to_numpy()
    H = list(np.flatnonzero(need > 0))
    L_punta, _ = correr(net, prof, HORA_PUNTA, l23)
    print(f"Comprobación: 2-3 a las 20 h del 15-01 = {L_punta:.2f} % (artículo: 82,34 %) · nudos {abajo}")

    print("\nB7) Duración de los eventos de 2030 (h seguidas : nº de eventos):")
    print(duraciones(need).to_string())

    A = [parte_a(net, prof, l23, abajo, H, 1.0, "2030")]
    B = [parte_b(net, prof, l23, abajo, need, 1.0, "2030")]

    tr = pd.read_csv(OUT / "trayectoria.csv")
    Vy = float(tr.loc[tr.anio == a.anio, "V_mw"].iloc[0])
    objetivo = LIM + S_LIN * Vy
    lo, hi = 1.0, 1.5                                   # alpha tal que la punta llega a 80 + s·V(año)
    for _ in range(14):
        mid = (lo + hi) / 2
        L, _ = correr(net, prof, HORA_PUNTA, l23, alpha=mid)
        lo, hi = (mid, hi) if L < objetivo else (lo, mid)
    print(f"\n{a.anio}: V = {Vy:.3f} MW → punta objetivo {objetivo:.2f} % · alpha = {hi:.4f}")
    A.append(parte_a(net, prof, l23, abajo, [HORA_PUNTA], hi, str(a.anio)))
    dia = HORA_PUNTA // 24
    need_y = np.zeros_like(need); need_y[dia * 24 + 19:dia * 24 + 21] = Vy   # activación de 2 h
    B.append(parte_b(net, prof, l23, abajo, need_y, hi, str(a.anio)))

    A, B = pd.concat(A), pd.concat(B)
    A.to_csv(OUT / "chequeo_ac_ubicacion.csv", index=False)
    B.to_csv(OUT / "chequeo_ac_rebote.csv", index=False)
    print("\nA) Error del ajuste lineal según dónde se recorta (V_ac/V_lineal − 1):")
    print(A.groupby(["caso", "forma"]).agg(err_med=("error_rel", "median"), err_max=("error_rel", "max"),
                                          vmin=("vmin_pu", "min"), L12_max=("L12_tras", "max")).round(3).to_string())
    print("\nB) Rebote: carga máxima de la 2-3 entre las 22 y las 24 h:")
    print(B.groupby(["caso", "payback"]).agg(L_sin=("L_sin", "max"), L_rebote=("L_rebote", "max"),
                                            vmin=("vmin_pu", "min")).round(2).to_string())


if __name__ == "__main__":
    main()
