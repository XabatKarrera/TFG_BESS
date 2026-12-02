"""Artículo 2 · revisión EPSR (2.ª ronda, R2-M1): equilibrio de referencia frente a las reglas reducidas.

Caso canónico de la teoría de subastas: la distribuidora compra K unidades iguales (bloques de q MW firmes)
a N ≥ K oferentes con una unidad cada uno; costes privados i.i.d. U[c_lo, c_hi] (k€/MW firme·año); reserva r.
  · Pay-as-bid, equilibrio simétrico (Bayes-Nash):  b(c) = c + ∫_c^r G(x) dx / G(c),
      G(x) = P(a lo sumo K−1 de los otros N−1 tienen coste < x)  (probabilidad de ganar con coste x).
  · Precio uniforme al primer rechazado (K+1): pujar el coste es dominante; precio = min(c_(K+1), r).
  · Equivalencia de ingresos: el pago esperado es el mismo con las dos reglas.
  · Si N = K todos son pivotales: con la reserva publicada pujan r (θ = 1) y m = 0.
Compara m de equilibrio con el de la regla reducida (θ ~ U(0,1) si N = K; ψ ~ U(0,1) en PAB si N > K) y da
el ψ implícito del equilibrio, ψ_eq(c) = (b(c) − c)/(p̂ − c), para justificar o corregir el rango de ψ.
Segundos. Uso: python scripts/articulo2/a2_equilibrio_referencia.py [--K 3] [--r 322]
"""
from __future__ import annotations

import argparse
from math import comb
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("results/articulo2")


def G(x, N, K, lo, hi):
    F = np.clip((x - lo) / (hi - lo), 0, 1)
    return sum(comb(N - 1, j) * F ** j * (1 - F) ** (N - 1 - j) for j in range(K))


def puja_pab(c, N, K, lo, hi, r, n=400):
    if c >= r:
        return c
    xs = np.linspace(c, r, n)
    g = G(xs, N, K, lo, hi)
    gc = G(np.array([c]), N, K, lo, hi)[0]
    return c + np.trapezoid(g, xs) / gc if gc > 0 else r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--K", type=int, default=3, help="bloques necesarios (≈ 3 en 2030: N = 3 cubre en el 90 %)")
    ap.add_argument("--r", type=float, default=322.0, help="reserva por MW firme (R(2030)/V ≈ 38,7/0,12)")
    ap.add_argument("--lo", type=float, default=16.9, help="coste residencial mínimo (2 × SRAD)")
    ap.add_argument("--hi", type=float, default=37.6, help="coste residencial máximo (Gils)")
    ap.add_argument("--n", type=int, default=20000)
    a = ap.parse_args()
    rng = np.random.default_rng(2026)
    filas = []
    for N in range(a.K, a.K + 10):
        c = rng.uniform(a.lo, a.hi, (a.n, N))
        cs = np.sort(c, axis=1)
        # uniforme al primer rechazado (veraz): K pagan min(c_(K+1), r); si N = K, pagan r
        p_unif = np.minimum(cs[:, a.K], a.r) if N > a.K else np.full(a.n, a.r)
        pago_u = a.K * p_unif
        # PAB de equilibrio: pagan su puja b(c_i) los K más baratos
        if N > a.K:
            grid = np.linspace(a.lo, a.hi, 200)
            bg = np.array([puja_pab(x, N, a.K, a.lo, a.hi, a.r) for x in grid])
            pago_p = np.interp(cs[:, :a.K], grid, bg).sum(axis=1)
        else:
            pago_p = np.full(a.n, a.K * a.r)
        # reglas reducidas del artículo
        if N > a.K:
            p_hat = cs[:, a.K - 1]                       # cierre uniforme con ofertas a coste (último aceptado)
            psi = rng.uniform(0, 1, (a.n, a.K))
            pago_red = (cs[:, :a.K] + psi * np.maximum(0, p_hat[:, None] - cs[:, :a.K])).sum(axis=1)
            psi_eq = ((np.interp(cs[:, :a.K], grid, bg) - cs[:, :a.K]) /
                      np.maximum(1e-9, p_hat[:, None] - cs[:, :a.K]))
            psi_eq = float(np.median(psi_eq[cs[:, :a.K] < p_hat[:, None] - 1e-6]))
        else:
            th = rng.uniform(0, 1, (a.n, a.K))
            pago_red = (cs + th * (a.r - cs)).sum(axis=1)
            psi_eq = np.nan
        tot = a.K * a.r
        filas.append({"N": N, "K": a.K, "N_menos_K": N - a.K,
                      "m_eq_PAB": 1 - pago_p.mean() / tot, "m_eq_uniforme_K+1": 1 - pago_u.mean() / tot,
                      "m_reducida_PAB": 1 - pago_red.mean() / tot, "psi_implicito_mediana": psi_eq,
                      "benchmark_1-c/R": 1 - c.mean() / a.r})
    df = pd.DataFrame(filas)
    OUT.mkdir(parents=True, exist_ok=True)
    df.round(4).to_csv(OUT / "rev_equilibrio_referencia.csv", index=False)
    pd.set_option("display.width", 200)
    print(df.round(3).to_string(index=False))
    print(f"Escrito {OUT / 'rev_equilibrio_referencia.csv'}")


if __name__ == "__main__":
    main()
