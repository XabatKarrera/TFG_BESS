"""Artículo 2 · Fig. 1: red CIGRE MV con la línea congestionada 2-3 y la zona aguas abajo (nudos 3-11).

Usa la topología y las coordenadas de pandapower (create_cigre_network_mv). Solo dibuja; no calcula.
Uso: python scripts/articulo2/a2_fig1_red.py [--salida results/articulo2/figuras/fig1_network.pdf]
"""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import pandapower.networks as pn

ROJO, AZUL, NARANJA, GRIS = "#D55E00", "#0072B2", "#E69F00", "#9a9a9a"
plt.rcParams.update({"font.family": "serif", "font.size": 8})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="results/articulo2/figuras/fig1_network.pdf")
    a = ap.parse_args()

    net = pn.create_cigre_network_mv(with_der=False)
    xy = {b: tuple(json.loads(g)["coordinates"]) for b, g in net.bus.geo.items()}
    abiertas = set(net.switch[(net.switch.et == "l") & ~net.switch.closed].element)
    abajo = set(range(3, 12))

    fig, ax = plt.subplots(figsize=(3.6, 4.6), constrained_layout=True)
    zona = FancyBboxPatch((0.3, 2.3), 8.4, 9.4, boxstyle="round,pad=0.1,rounding_size=0.6",
                          fc="#EAF2FA", ec=AZUL, lw=0.8, ls="--", zorder=0)
    ax.add_patch(zona)
    ax.text(0.4, 2.0, "Downstream zone (buses 3–11): the only possible bidders", color=AZUL, fontsize=6.5, va="top")

    for _, l in net.line.iterrows():
        (x1, y1), (x2, y2) = xy[l.from_bus], xy[l.to_bus]
        if l.name in abiertas:
            ax.plot([x1, x2], [y1, y2], ":", color=GRIS, lw=0.8, zorder=1)
        elif (l.from_bus, l.to_bus) == (2, 3):
            ax.plot([x1, x2], [y1, y2], "-", color=ROJO, lw=3.0, zorder=2)
            ax.text(x1 + 0.3, 12.5, "Line 2–3, congested\nfrom 2029", color=ROJO, fontsize=6.5, va="center")
        else:
            col = "black" if {l.from_bus, l.to_bus} <= abajo | {1, 2} else GRIS
            ax.plot([x1, x2], [y1, y2], "-", color=col, lw=1.1, zorder=1)

    # transformadores HV/MV (bus 0 → 1 y 0 → 12)
    for b in (1, 12):
        (x0, y0), (x1, y1) = xy[0], xy[b]
        ax.plot([x0, x1], [y0, y1], "-", color=GRIS if b == 12 else "black", lw=1.1, zorder=1)
    ax.text(xy[0][0], xy[0][1] + 0.45, "110 kV", ha="center", fontsize=6.5)
    ax.text((xy[0][0] + xy[1][0]) / 2 - 0.2, (xy[0][1] + xy[1][1]) / 2 + 0.35, "T0-1", fontsize=6.5, ha="right")

    cargas = net.load.groupby("bus").name.apply(lambda s: ",".join(n.split()[-1] for n in s))
    for b, (x, y) in xy.items():
        dentro = b in abajo
        ax.plot(x, y, "o", ms=5 if b else 7, mfc="white" if not dentro else AZUL,
                mec="black" if b in abajo | {0, 1, 2} else GRIS, zorder=3)
        if b == 0:
            continue
        ax.text(x - 0.25, y + 0.25, str(b), fontsize=6.5, ha="right",
                color="black" if b in abajo | {0, 1, 2} else GRIS)
        if dentro and b in cargas.index:
            dy = (0.15, "bottom") if b == 3 else (-0.35, "top")
            ax.text(x + 0.25, y + dy[0], cargas[b], fontsize=5.8, color=NARANJA, va=dy[1])

    ax.plot([], [], "o", mfc=AZUL, mec="black", label="Bus with possible bidders")
    ax.plot([], [], "-", color=ROJO, lw=3, label="Congested line")
    ax.plot([], [], ":", color=GRIS, label="Open switch")
    ax.plot([], [], "-", color=GRIS, label="Feeder 2 (not involved)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=2, fontsize=6, frameon=False)
    ax.set_xlim(-0.2, 11.2)
    ax.set_ylim(1.2, 17.0)
    ax.set_aspect("equal")
    ax.axis("off")

    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.salida)
    fig.savefig(Path(a.salida).with_suffix(".png"), dpi=200)
    print(f"Guardada: {a.salida}")


if __name__ == "__main__":
    main()
