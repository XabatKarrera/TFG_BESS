"""Artículo 2 · Fig. 6 (revisión EPSR, B3/B4): (a) m frente a θ; (b) P(cubre) y m frente a V / flexibilidad firme.

Lee las salidas de a2_revision_b3b4.py (no simula):
  results/articulo2/rev_b3_theta.csv, results/articulo2/rev_b4_escala.csv
Uso: python scripts/articulo2/a2_fig6_theta_escala.py [--salida results/articulo2/fig6_theta_escala.pdf]
"""
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

D = Path("results/articulo2")
KAPPA = 0.07                      # c/R central en 2030 (residencial)
AZUL, NARANJA, VERDE, GRIS = "#0072B2", "#D55E00", "#009E73", "#555555"
plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False})


def centro(tramo: str) -> float:
    a, b = tramo.strip("([]").split(",")
    return (max(float(a), 0.0) + float(b)) / 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(D / "fig6_theta_escala.pdf"))
    a = ap.parse_args()

    t = pd.read_csv(D / "rev_b3_theta.csv")
    t = t[~t.con_bateria.astype(bool)].copy()
    t["th"] = t.theta_tramo.map(centro)
    e = pd.read_csv(D / "rev_b4_escala.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 2.8), constrained_layout=True)

    # (a) m frente a θ
    series = [("independientes", 2, AZUL, "Independent, $N=2$"),
              ("independientes", 5, VERDE, "Independent, $N=5$"),
              ("un_agregador", 6, NARANJA, "One aggregator, $N=6$")]
    for caso, n, col, lab in series:
        for regla, ls in (("pay_as_bid", "-"), ("uniforme", "--")):
            s = t[(t.caso == caso) & (t.N_demanda == n) & (t.regla == regla)].sort_values("th")
            ax1.plot(s.th, s["median"], ls, color=col, marker="o", ms=2.5, lw=1.2,
                     label=lab if regla == "pay_as_bid" else None)
    th = np.linspace(0, 1, 50)
    ax1.plot(th, (1 - th) * (1 - KAPPA), ":", color=GRIS, lw=1, label=r"$(1-\theta)(1-c/R)$")
    for x, txt in ((2 / 3, "secret\nreserve"), (1.0, "public\nreserve")):
        ax1.axvline(x, color=GRIS, lw=0.6, alpha=0.6)
        ax1.text(x - 0.02, 0.03, txt, ha="right", va="bottom", fontsize=6.5, color=GRIS)
    ax1.set(xlim=(0, 1.02), ylim=(0, 1), xlabel=r"Pivotal margin $\theta$", ylabel="DSO share $m$ (median)")
    ax1.set_title("(a) 2030 auction; solid: PAB, dashed: uniform", fontsize=8, loc="left")
    ax1.legend(fontsize=6.5, loc="lower left")

    # (b) escala
    p = e[e.regla == "pay_as_bid"].sort_values("V_sobre_flex")
    u = e[e.regla == "uniforme"].sort_values("V_sobre_flex")
    ax2.plot(p.V_sobre_flex, p.p_cubre, "-", color="black", marker="s", ms=2.5, lw=1.2, label="$P$(cover)")
    ax2.plot(p.V_sobre_flex, p.m_mediana, "-", color=AZUL, marker="o", ms=2.5, lw=1.2, label="$m$, PAB")
    ax2.plot(u.V_sobre_flex, u.m_mediana, "--", color=AZUL, marker="o", ms=2.5, lw=1.2, label="$m$, uniform")
    ax2.axhline(0.9, color=GRIS, lw=0.6, ls=":")
    ax2.axvline(0.55, color=GRIS, lw=0.6, alpha=0.6)
    ax2.text(0.56, 0.05, r"$V \approx 0.55\,F$", fontsize=6.5, color=GRIS)
    for _, r in p.iterrows():
        if r.anio in (2030, 2032, 2034, 2036):
            ax2.annotate(int(r.anio), (r.V_sobre_flex, r.p_cubre), textcoords="offset points",
                         xytext=(2, 4), fontsize=6, color=GRIS)
    ax2.set(xlim=(0, 1.45), ylim=(0, 1.05), xlabel="Need / firm downstream flexibility, $V/F$",
            ylabel="Probability / share")
    ax2.set_title("(b) Trajectory 2029–2037, independent bidders", fontsize=8, loc="left")
    ax2.legend(fontsize=6.5, loc="lower left")

    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.salida)
    fig.savefig(Path(a.salida).with_suffix(".png"), dpi=200)
    print(f"Guardada: {a.salida}")


if __name__ == "__main__":
    main()
