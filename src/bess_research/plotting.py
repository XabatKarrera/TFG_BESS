"""Figuras comparativas de la demostración (matplotlib, sin ejes dobles)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# Paleta categórica validada (orden fijo) y tintas de texto/ejes
BASE, BESS = "#2a78d6", "#eb6834"   # sin BESS, con BESS
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"

plt.rcParams.update({
    "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.titlecolor": INK, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.labelsize": 9,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8, "legend.frameon": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 2,
    "figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight",
})


def _limit(ax, y, label):
    ax.axhline(y, color=INK2, lw=1, ls="--")
    ax.annotate(label, (0, y), xytext=(2, 3), textcoords="offset points", fontsize=7, color=INK2)


def plot_results(profiles: pd.DataFrame, base_ac: pd.DataFrame, bess_ac: pd.DataFrame,
                 op: pd.DataFrame, v_lin: np.ndarray, v_ac: np.ndarray, sc: dict,
                 fig_dir: Path, name: str) -> list[Path]:
    h = np.arange(len(profiles))
    lim, bat = sc["limits"], sc["battery"]
    paths = []

    # 1. Red: tensión mínima, carga del transformador y pérdidas (AC)
    fig, axes = plt.subplots(3, 1, figsize=(7.5, 8), sharex=True)
    panels = [("v_min_pu", "Tensión mínima de la red de MT (pu)", (lim["v_min_pu"], f"{lim['v_min_pu']} pu")),
              ("max_trafo_loading_pct", "Carga máxima de transformadores (%)", (lim["loading_max_percent"], "100 %")),
              ("losses_mw", "Pérdidas en líneas y transformadores (MW)", None)]
    for ax, (col, title, limit) in zip(axes, panels):
        ax.plot(h, base_ac[col], color=BASE, label="Sin BESS")
        ax.plot(h, bess_ac[col], color=BESS, label="Con BESS")
        if limit:
            _limit(ax, *limit)
        ax.set_title(title, loc="left")
    axes[0].legend(loc="lower left", ncols=2)
    axes[-1].set_xlabel("Hora")
    axes[-1].set_xticks(h[::2])
    fig.suptitle("Flujo de potencia AC: caso base frente a solución optimizada", x=0.02, ha="left",
                 fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout()
    paths.append(fig_dir / f"{name}_red_ac.png")
    fig.savefig(paths[-1])
    plt.close(fig)

    # 2. Operación de la batería instalada: potencia, SOC y precio
    fig, axes = plt.subplots(3, 1, figsize=(7.5, 8), sharex=True)
    for bus, o in op.groupby("bus"):
        o = o.sort_values("time")
        p_net = (o.p_discharge_mw - o.p_charge_mw).to_numpy()
        axes[0].bar(h, p_net, color=BESS, width=0.8, label=f"Nudo {bus}")
        soc = np.concatenate([[bat["soc_initial"]], o.soc_end.to_numpy()])
        axes[1].plot(np.arange(len(soc)), soc, color=BESS, marker="o", ms=3, label=f"Nudo {bus}")
    axes[0].axhline(0, color=INK2, lw=0.8)
    axes[0].set_title("Potencia de la batería (MW; + descarga, − carga)", loc="left")
    _limit(axes[1], bat["soc_max"], "SOC máx.")
    _limit(axes[1], bat["soc_min"], "SOC mín.")
    axes[1].set_title("Estado de carga al inicio de cada hora (p.u.)", loc="left")
    axes[1].set_ylim(0, 1)
    price = profiles.price_eur_mwh.to_numpy()
    axes[2].step(np.append(h, h[-1] + 1), np.append(price, price[-1]), where="post", color=INK2)
    axes[2].set_title("Precio de la energía (EUR/MWh)", loc="left")
    axes[-1].set_xlabel("Hora")
    axes[-1].set_xticks(h[::2])
    fig.suptitle("Operación óptima de la batería (modelo linealizado)", x=0.02, ha="left",
                 fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout()
    paths.append(fig_dir / f"{name}_operacion_bess.png")
    fig.savefig(paths[-1])
    plt.close(fig)

    # 3. Validación: tensiones del modelo lineal frente a AC
    fig, ax = plt.subplots(figsize=(5.5, 5))
    lo, hi = float(min(v_lin.min(), v_ac.min())) - 0.005, float(max(v_lin.max(), v_ac.max())) + 0.005
    ax.plot([lo, hi], [lo, hi], color=INK2, lw=1, ls="--")
    ax.scatter(v_ac.ravel(), v_lin.ravel(), s=14, color=BASE, edgecolor="white", linewidth=0.5)
    err = np.abs(v_lin - v_ac).max()
    ax.set_title(f"Tensión lineal frente a AC (error máx. {err:.4f} pu)", loc="left")
    ax.set_xlabel("Flujo AC (pu)")
    ax.set_ylabel("Modelo linealizado (pu)")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    fig.tight_layout()
    paths.append(fig_dir / f"{name}_validacion_lineal.png")
    fig.savefig(paths[-1])
    plt.close(fig)
    return paths
