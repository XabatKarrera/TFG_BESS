"""Artículo 2 · Energy · Graphical abstract (13 × 5 cm; ≥ 1328 × 531 px; Energy no lo exige).

Tres bloques: (1) problema: línea congestionada y proveedores aguas abajo; (2) método: subasta local + Monte Carlo;
(3) resultado: beneficio esperado del mejor plan frente a la fiabilidad conjunta exigida (zona 1, c = 3 k€/MWh,
K_f = 10 k€, pay-as-bid, sin batería), con los años de aplazamiento y el precio de la fiabilidad.
Los números salen de plazo_fallo2_tray2_2c_va_ac_n2000_precio.csv (los mismos que la Fig. 5a); no hay ninguno a mano.
Salida: results/articulo2/figuras/graphical_abstract.{pdf,png} y graphical_abstract_datos.csv.
Uso: python scripts/articulo2/a2_graphical_abstract.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

OUT = Path("results/articulo2")
FIG = OUT / "figuras"
MM = 1 / 25.4
C = {"b": "#257de0", "o": "#f47230", "a": "#00b894", "y": "#f2a600", "g": "#7a7a7a"}
TXT, TXT2 = "#222222", "#555555"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7, "axes.titlesize": 7.5, "axes.labelsize": 7,
                     "xtick.labelsize": 6.5, "ytick.labelsize": 6.5, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#8c8c8c", "pdf.fonttype": 42})
CASO, C_FALLO, K_F = "tray2_2c_va_ac_n2000", 3, 10


def flecha(fig, x0: float, x1: float, y: float = 0.5) -> None:
    fig.add_artist(matplotlib.patches.FancyArrowPatch((x0, y), (x1, y), transform=fig.transFigure,
                                                      arrowstyle="-|>", mutation_scale=9, lw=1.2, color="#555555"))


def problema(ax) -> None:
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.plot(0.5, 0.93, "o", ms=7, mfc="white", mec="black", mew=0.8)
    ax.text(0.57, 0.93, "HV/MV", va="center", fontsize=6.5, color=TXT2)
    ax.plot([0.5, 0.5], [0.89, 0.62], color=C["b"], lw=3.2, solid_capstyle="butt")
    ax.text(0.55, 0.755, "congested\nline", va="center", fontsize=6.5, color=TXT)
    ax.add_patch(FancyBboxPatch((0.06, 0.04), 0.88, 0.56, boxstyle="round,pad=0.01,rounding_size=0.05",
                                fc="#eaf2fc", ec=C["b"], lw=0.8, ls="--"))
    ax.plot([0.18, 0.82], [0.52, 0.52], color="black", lw=1.0)
    ax.plot([0.5, 0.5], [0.62, 0.52], color="black", lw=1.0)
    for x, t in ((0.18, "R"), (0.395, "CI"), (0.61, "EV")):
        ax.plot([x, x], [0.52, 0.40], color="black", lw=0.8)
        ax.plot(x, 0.36, "o", ms=11, mfc=C["b"], mec="black", mew=0.6)
        ax.text(x, 0.36, t, ha="center", va="center", fontsize=6, color="white", fontweight="bold")
    ax.plot([0.82, 0.82], [0.52, 0.42], color="black", lw=0.8)
    ax.add_patch(Rectangle((0.755, 0.30), 0.13, 0.12, fc=C["a"], ec="black", lw=0.6))
    ax.text(0.82, 0.36, "BESS", ha="center", va="center", fontsize=5, color="white", fontweight="bold")
    ax.text(0.5, 0.13, "flexible demand and\na third-party battery", ha="center", va="center",
            fontsize=5.8, color=TXT2)


def metodo(ax) -> None:
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    for y0, h, tit, txt in ((0.52, 0.40, "Yearly auction", "reserve price =\nvalue of deferring\nthe reinforcement"),
                            (0.04, 0.40, "Monte Carlo", "costs, reliability,\ndelivery, market\npower")):
        ax.add_patch(FancyBboxPatch((0.04, y0), 0.92, h, boxstyle="round,pad=0.01,rounding_size=0.05",
                                    fc="#f4f4f4", ec=C["g"], lw=0.8))
        ax.text(0.5, y0 + h - 0.07, tit, ha="center", va="top", fontsize=6.8, fontweight="bold", color=TXT)
        ax.text(0.5, y0 + h - 0.17, txt, ha="center", va="top", fontsize=6, color=TXT2, linespacing=1.15)


def resultado(ax) -> pd.DataFrame:
    p = pd.read_csv(OUT / f"plazo_fallo2_{CASO}_precio.csv")
    p = p[(p.regla == "pay_as_bid") & (~p.con_bateria.astype(bool)) & np.isclose(p.coste_keur_mwh, C_FALLO)
          & np.isclose(p.fijo_keur, K_F)].sort_values("p_min_conjunta")
    if p.empty:
        raise SystemExit(f"sin filas para c = {C_FALLO}, K_f = {K_F} en plazo_fallo2_{CASO}_precio.csv")
    ax.plot(p.p_min_conjunta, p.beneficio_med_keur, "-o", color=C["b"], lw=1.5, ms=3.5)
    previo = None
    for _, r in p.iterrows():                                          # años, solo donde cambian
        t = int(r.T_plan) + 1                                         # año del refuerzo
        if t != previo:
            ax.annotate(f"\u2019{t % 100:02d}", (r.p_min_conjunta, r.beneficio_med_keur), textcoords="offset points",
                        xytext=(3 if r.p_min_conjunta < 0.01 else 0, 5),
                        ha="left" if r.p_min_conjunta < 0.01 else "center", fontsize=6, color=TXT)
        previo = t
    bmax = p.beneficio_med_keur.max()
    r09 = p[np.isclose(p.p_min_conjunta, 0.9)].iloc[0]
    xa = 0.985
    ax.annotate("", xy=(xa, r09.beneficio_med_keur), xytext=(xa, bmax),
                arrowprops=dict(arrowstyle="<->", color=TXT2, lw=0.8, shrinkA=0, shrinkB=0))
    ax.plot([0.0, xa], [bmax, bmax], ls=":", color=C["g"], lw=0.7)
    ax.text(xa, r09.beneficio_med_keur - 12, f"price of reliability (0.9): {r09.precio_fiabilidad_keur:.0f} k€",
            ha="right", va="top", fontsize=5.8, color=TXT2)
    ax.set_xlim(-0.04, 1.0)
    ax.set_ylim(0, bmax * 1.18)
    ax.set_xlabel("Required reliability of the plan")
    ax.set_ylabel("Expected benefit (k€)")
    ax.text(0.02, 0.04, "labels: reinforcement year", transform=ax.transAxes, ha="left", va="bottom",
            fontsize=5.5, color=TXT2)
    ax.grid(True, color="#e6e6e6", lw=0.5)
    return p[["p_min_conjunta", "T_plan", "anios_aplazamiento", "beneficio_med_keur", "precio_fiabilidad_keur",
              "p_conjunta_T"]]


def main() -> None:
    fig = plt.figure(figsize=(130 * MM, 50 * MM))
    a1 = fig.add_axes([0.01, 0.06, 0.29, 0.80])
    a2 = fig.add_axes([0.35, 0.06, 0.20, 0.80])
    a3 = fig.add_axes([0.68, 0.22, 0.30, 0.64])
    problema(a1)
    metodo(a2)
    D = resultado(a3)
    flecha(fig, 0.305, 0.345)
    flecha(fig, 0.555, 0.60)
    for x, t in ((0.155, "Congested line"), (0.45, "Local flexibility market"), (0.80, "Reliability vs. deferral")):
        fig.text(x, 0.955, t, ha="center", va="top", fontsize=7.5, color=TXT)
    fig.text(0.01, 0.0, "CIGRE MV case study, 2029–2037", ha="left", va="bottom", fontsize=5.5, color=TXT2)
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "graphical_abstract.pdf")
    fig.savefig(FIG / "graphical_abstract.png", dpi=400)
    D.round(4).to_csv(FIG / "graphical_abstract_datos.csv", index=False)
    w, h = fig.get_size_inches() * 400
    print(f"Guardada: {FIG / 'graphical_abstract.pdf'}  (PNG {w:.0f} × {h:.0f} px)")
    print(D.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
