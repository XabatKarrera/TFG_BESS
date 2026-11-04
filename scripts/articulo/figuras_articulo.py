"""Figuras del Artículo 1 (EPSR) en inglés, a partir de los CSV de results/.

Uso (desde la raíz del repo):
    python scripts/articulo/figuras_articulo.py
    python scripts/articulo/figuras_articulo.py --results results --out results/articulo/figuras

Genera PDF (vectorial, para el envío) y PNG a 300 ppp (para revisar):
    fig2_profiles      perfiles 2030/2050 (energía diaria y día medio de invierno)
    fig3_energy_test   prueba de energía diaria (exceso S frente a hueco H), 2030 vs 2050
    fig4_costs         coste anual equivalente por alternativa
    fig5_pattern       carga máxima por hora local y patrón 0.1 (refuerzo 2030)
    fig6_hosting       capacidad de acogida firme y flexible
Solo lee CSV; no ejecuta simulaciones.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

MM = 1 / 25.4
W1, W15, W2 = 90 * MM, 140 * MM, 190 * MM  # ancho de una columna, 1,5 y dos columnas

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
    "font.size": 8,
    "axes.titlesize": 8,
    "axes.labelsize": 8,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "legend.fontsize": 7,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#e3e3e3",
    "grid.linewidth": 0.5,
    "axes.axisbelow": True,
    "axes.linewidth": 0.6,
    "lines.linewidth": 1.2,
    "pdf.fonttype": 42,
    "savefig.dpi": 300,
})

# Colores fijos por entidad (validados: daltonismo con codificación secundaria)
BLUE, ORANGE, TEAL, MAGENTA, GREY = "#2F5D9E", "#D08C00", "#009E73", "#B5446E", "#8A8A8A"
LIGHT_BLUE, LIGHT_ORANGE = "#9DB5D8", "#EBC77A"
LIMIT_RED = "#C0392B"

MONTHS = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]
MONTH_STARTS = pd.date_range("2025-01-01", periods=12, freq="MS").dayofyear.values - 1
ELEMENT_EN = {"Trafo 0-1": "Transformer 0-1", "Trafo 0-12": "Transformer 0-12"}


def en(name: str) -> str:
    return ELEMENT_EN.get(name, name)


def local_index(n: int) -> pd.DatetimeIndex:
    """Índice horario de 2025: la fila 0 es 2025-01-01 00:00 hora local, como en build_profiles
    (time.timezone = Europe/Madrid) y en los scripts de datos."""
    return pd.date_range("2025-01-01", periods=n, freq="h", tz="Europe/Madrid")


def month_axis(ax):
    ax.set_xticks(MONTH_STARTS)
    ax.set_xticklabels(MONTHS)
    ax.set_xlim(0, 364)


def save(fig, out: Path, name: str):
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(out / f"{name}.png", bbox_inches="tight")
    plt.close(fig)
    print(f"  {name}")


# --------------------------------------------------------------------------- Fig. 2
def fig2_profiles(res: Path, out: Path):
    fig, axes = plt.subplots(2, 2, figsize=(W2, 105 * MM), sharey="row")
    cats = [("demanda_comercial_industrial_mw", "C/I demand", BLUE),
            ("demanda_residencial_mw", "Residential demand", MAGENTA),
            ("ve_mw", "EV charging", ORANGE)]
    for j, year in enumerate((2030, 2050)):
        h = pd.read_csv(res / f"comparacion_anual/{year}_anual/sin_actuar/horas.csv")
        h.index = local_index(len(h))
        # (a) energía diaria a lo largo del año
        d = h.resample("D").sum(numeric_only=True).iloc[:365]
        x = np.arange(len(d))
        ax = axes[0, j]
        ax.stackplot(x, *[d[c] for c, _, _ in cats], colors=[c for _, _, c in cats],
                     labels=[l for _, l, _ in cats], linewidth=0)
        ax.plot(x, d["fv_mw"], color=TEAL, lw=1.0, label="PV generation")
        month_axis(ax)
        ax.set_title(f"({'a' if j == 0 else 'b'}) {year}: daily energy", loc="left")
        if j == 0:
            ax.set_ylabel("MWh/day")
        # (b) día medio de invierno (diciembre a febrero), hora local
        w = h[h.index.month.isin([12, 1, 2])]
        p = w.groupby(w.index.hour).mean(numeric_only=True)
        ax = axes[1, j]
        ax.stackplot(p.index, *[p[c] for c, _, _ in cats], colors=[c for _, _, c in cats], linewidth=0)
        ax.plot(p.index, p["fv_mw"], color=TEAL, lw=1.0)
        ax.set_xticks(range(0, 24, 3))
        ax.set_xlim(0, 23)
        ax.set_xlabel("Local hour")
        ax.set_title(f"({'c' if j == 0 else 'd'}) {year}: average winter day (Dec–Feb)", loc="left")
        if j == 0:
            ax.set_ylabel("MW")
    h0, l0 = axes[0, 0].get_legend_handles_labels()
    fig.legend(h0, l0, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    save(fig, out, "fig2_profiles")


# --------------------------------------------------------------------------- Fig. 3
def fig3_energy_test(res: Path, out: Path, elements=("Trafo 0-1", "Line 1-2")):
    fig, axes = plt.subplots(2, len(elements), figsize=(W2, 95 * MM), sharex=True, sharey=True)
    for i, year in enumerate((2030, 2050)):
        e = pd.read_csv(res / f"{year}/sin_actuar_{year}_anual/diagnostico/energia_diaria.csv")
        for j, name in enumerate(elements):
            ax = axes[i, j]
            s = e[e["nombre"] == name].sort_values("dia")
            for day in s.loc[s["imposible"], "dia"]:
                ax.axvspan(day - 0.5, day + 0.5, color="#F2C4C4", lw=0, zorder=0)
            ax.plot(s["dia"], s["hueco"], color=BLUE, lw=0.8, label="Headroom H (recoverable)")
            ax.plot(s["dia"], s["exceso"], color=MAGENTA, lw=0.8, label="Excess S above 80%")
            n = int(s["imposible"].sum())
            ax.set_title(f"({'abcd'[i * len(elements) + j]}) {en(name)}, {year}: {n} infeasible days", loc="left")
            month_axis(ax)
            if j == 0:
                ax.set_ylabel("%·h per day")
    handles = [plt.Line2D([], [], color=MAGENTA, lw=1.2, label="Excess S above 80%"),
               plt.Line2D([], [], color=BLUE, lw=1.2, label="Headroom ηH below 80%"),
               Patch(color="#F2C4C4", label="Infeasible day for energy-shifting resources (S > ηH)")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    save(fig, out, "fig3_energy_test")


# --------------------------------------------------------------------------- Fig. 4
COST_PLANS = {
    "2030_anual": [("refuerzo", "Reinforce-\nment"), ("baterias", "Battery\n(arbitrage)"),
                   ("baterias_hibrido", "Hybrid\n(T + battery)"), ("baterias_hibrido_arbitraje", "Hybrid\n(arbitrage)")],
    "2050_anual": [("refuerzo", "Reinforce-\nment"), ("baterias_hibrido", "Hybrid\n(T + battery)"),
                   ("flex_hibrido", "Hybrid\n(T + reduction)"), ("flex_ve_hibrido", "Hybrid\n(+ EV shift)")],
}


def fig4_costs(res: Path, out: Path):
    c = pd.read_csv(res / "comparacion_anual/costes.csv")
    parts = [("inversion_anualizada_eur_anio", "Annualised investment", BLUE),
             ("om_eur_anio", "O&M", "#5B86C4"),
             ("degradacion_eur_anio", "Battery degradation", LIGHT_BLUE),
             ("flexibilidad_eur_anio", "Flexibility payment", ORANGE)]
    fig, axes = plt.subplots(1, 2, figsize=(W2, 75 * MM), sharey=True)
    for ax, (year, plans) in zip(axes, COST_PLANS.items()):
        for k, (key, label) in enumerate(plans):
            r = c[(c["anio"] == year) & (c["clave"] == key)].iloc[0]
            if not bool(r["resuelve"]):
                ax.text(k, 40, "Infeasible\nat any size", ha="center", va="bottom", fontsize=7,
                        color="#555555", style="italic")
                continue
            bottom = 0.0
            for col, _, colr in parts:
                v = r[col] / 1e3
                if v > 0:
                    ax.bar(k, v, 0.55, bottom=bottom, color=colr, edgecolor="white", linewidth=0.6)
                    bottom += v
            loss = r["delta_perdidas_eur_anio"] / 1e3
            ax.bar(k, loss, 0.55, color="#C9C6BC", edgecolor="white", linewidth=0.6)
            total = r["coste_anual_red_eur_anio"] / 1e3
            ax.plot(k, total, "D", color="black", ms=5, zorder=5)
            ax.text(k, bottom + 6, f"{total:.1f}", ha="center", va="bottom", fontsize=7, fontweight="bold")
            if abs(r["arbitraje_eur_anio"]) > 1000:  # solo si el arbitraje es material
                net = r["coste_anual_con_arbitraje_eur_anio"] / 1e3
                ax.plot(k, net, "D", mfc="white", mec="black", ms=5, zorder=6)
                ax.text(k + 0.32, net, f"net {net:.1f}", va="center", fontsize=6.5, color="#333333")
        ax.axhline(0, color="#555555", lw=0.6)
        ax.set_xticks(range(len(plans)))
        ax.set_xticklabels([p[1] for p in plans])
        ax.set_title(f"({'a' if year.startswith('2030') else 'b'}) {year[:4]}", loc="left")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Equivalent annual cost (k€/yr)")
    handles = [Patch(color=colr, label=lab) for _, lab, colr in parts]
    handles += [Patch(color="#C9C6BC", label="Δ network losses (negative = saving)"),
                plt.Line2D([], [], marker="D", ls="", color="black", ms=5, label="Total cost for the network"),
                plt.Line2D([], [], marker="D", ls="", mfc="white", mec="black", ms=5, label="Net of third-party arbitrage")]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.1))
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    save(fig, out, "fig4_costs")


# --------------------------------------------------------------------------- Fig. 5
def fig5_pattern(res: Path, out: Path, year=2030,
                 elements=(("Trafo 0-12", ORANGE), ("Line 3-8", BLUE), ("Line 3-4", TEAL))):
    d = res / f"comparacion_anual/{year}_anual/refuerzo"  # diagnóstico vigente (20-10)
    t = pd.read_csv(d / "trafos.csv", usecols=["hora", "nombre", "carga_pct"])
    l = pd.read_csv(d / "lineas.csv", usecols=["hora", "nombre", "carga_pct"])
    df = pd.concat([t, l])
    df = df[df["nombre"].isin([e for e, _ in elements])]
    idx = local_index(int(df["hora"].max()) + 1)
    df["h_local"] = idx.hour[df["hora"].values]
    prof = df.groupby(["nombre", "h_local"])["carga_pct"].max().unstack(0)
    allowed = [h for h in range(24) if h < 8 or 11 <= h < 18]  # patrón 0.1

    fig, ax = plt.subplots(figsize=(W15, 62 * MM))
    for a, b in ((-0.5, 7.5), (10.5, 17.5)):
        ax.axvspan(a, b, color="#E3F1E8", lw=0, zorder=0)
    ax.axhline(80, color=LIMIT_RED, ls="--", lw=0.8)
    ax.text(9, 81, "80% limit", ha="center", va="bottom", fontsize=6.5, color=LIMIT_RED)
    for name, colr in elements:
        ax.plot(prof.index, prof[name], color=colr, marker="o", ms=2.5, label=en(name))
    # márgenes de la ecuación (9) en el trafo
    tr = prof["Trafo 0-12"]
    h_all, h_ok = int(tr.idxmax()), int(tr[allowed].idxmax())
    for hh, lab in ((h_all, "firm"), (h_ok, "flexible")):
        ax.annotate("", xy=(hh, tr[hh]), xytext=(hh, 80),
                    arrowprops=dict(arrowstyle="<->", color="black", lw=0.7, shrinkA=0, shrinkB=0))
        small = 80 - tr[hh] < 10  # margen pequeño: etiqueta por encima del límite
        ax.text(hh - 0.3, 85 if small else (tr[hh] + 80) / 2, f"{lab} headroom" if small else f"{lab}\nheadroom",
                fontsize=6.5, va="center", ha="right")
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlim(-0.5, 23.5)
    ax.set_xlabel("Local hour")
    ax.set_ylabel("Maximum loading over the year (%)")
    handles, labels = ax.get_legend_handles_labels()
    handles.append(Patch(color="#E3F1E8", label="Hours permitted by pattern 0.1"))
    ax.set_ylim(0, 92)
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    save(fig, out, "fig5_pattern")


# --------------------------------------------------------------------------- Fig. 6
HC_NETWORKS = {
    2030: [("refuerzo_2030_anual", "Reinforcement", BLUE, LIGHT_BLUE),
           ("baterias_hibrido_2030_anual", "Hybrid", ORANGE, LIGHT_ORANGE)],
    2050: [("refuerzo_2050_anual", "Reinforcement", BLUE, LIGHT_BLUE),
           ("flex_hibrido_2050_anual_p25", "Hybrid", ORANGE, LIGHT_ORANGE)],
}


def fig6_hosting(res: Path, out: Path, buses=(5, 10, 12, 14)):
    c = pd.read_csv(res / "capacidad_acogida/capacidad.csv")
    fig, axes = plt.subplots(1, 2, figsize=(W2, 70 * MM))
    w = 0.36
    for ax, (year, nets) in zip(axes, HC_NETWORKS.items()):
        for k, (esc, lab, dark, light) in enumerate(nets):
            x = np.arange(len(buses)) + (k - 0.5) * w
            sub = c[c["escenario"] == esc].set_index(["nudo", "acceso"])["p_max_mw"]
            firm = np.array([sub.get((b, "firme"), np.nan) for b in buses])
            flex = np.array([sub.get((b, "flexible"), np.nan) for b in buses])
            ax.bar(x, flex, w * 0.92, color=light, hatch="////", edgecolor="white", linewidth=0)
            ax.bar(x, firm, w * 0.92, color=dark, edgecolor="white", linewidth=0.4)
            for xi, f0, f1 in zip(x, firm, flex):
                top = f"{f1:.2f}" if f1 > 0 else "0"
                ax.text(xi, f1, top, ha="center", va="bottom", fontsize=6)
        ax.set_xticks(range(len(buses)))
        ax.set_xticklabels([f"Bus {b}" for b in buses])
        ax.axvline(1.5, color="#999999", lw=0.6, ls=":")
        ymax = c[c["escenario"].isin([n[0] for n in nets])]["p_max_mw"].max() * 1.22
        ax.set_ylim(0, ymax)
        ax.text(0.5, ymax, "Feeder 1", ha="center", va="top", fontsize=7, color="#555555")
        ax.text(2.5, ymax, "Feeder 2", ha="center", va="top", fontsize=7, color="#555555")
        ax.set_title(f"({'a' if year == 2030 else 'b'}) {year}", loc="left")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Hosting capacity of a new customer (MW)")
    handles = [Patch(color=BLUE, label="Reinforcement, firm"),
               Patch(facecolor=LIGHT_BLUE, hatch="////", edgecolor="white", label="Reinforcement, type-0 flexible"),
               Patch(color=ORANGE, label="Hybrid, firm"),
               Patch(facecolor=LIGHT_ORANGE, hatch="////", edgecolor="white", label="Hybrid, type-0 flexible")]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.05))
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    save(fig, out, "fig6_hosting")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", type=Path, default=Path("results"))
    ap.add_argument("--out", type=Path, default=Path("results/articulo/figuras"))
    a = ap.parse_args()
    print(f"Figuras en {a.out}:")
    fig2_profiles(a.results, a.out)
    fig3_energy_test(a.results, a.out)
    fig4_costs(a.results, a.out)
    fig5_pattern(a.results, a.out)
    fig6_hosting(a.results, a.out)
