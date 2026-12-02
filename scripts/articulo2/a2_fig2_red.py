"""Artículo 2 · SEGAN · Fig. 2: red CIGRE MV con las dos zonas de congestión (sustituye a fig1_network de la rev2).

Zona 1: nudos 3–11, aguas abajo de la línea 2-3. Zona 2: nudos de zona2_param.json (13–14), aguas abajo de la 12-13,
con la 13-14 encadenada. Años de congestión de la zona 2 leídos de zona2_param.json. Proveedores de cada nudo leídos de
proveedores_2030.csv y proveedores_z2_2030.csv (si falta alguno, usa los nombres de las cargas de pandapower).
Solo dibuja; no calcula. Uso: python scripts/articulo2/a2_fig2_red.py
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pandapower.networks as pn  # noqa: E402
from matplotlib.legend_handler import HandlerTuple  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

OUT = Path("results/articulo2")
SAL = OUT / "figuras" / "fig2"
MM = 1 / 25.4
Z1, Z2, GRIS, TXT, TXT2 = "#257de0", "#f47230", "#9a9a9a", "#222222", "#555555"   # paleta de las Figs. 3–7
FONDO = {Z1: "#eaf2fc", Z2: "#fdeee5"}
ORDEN = ["R", "CI", "EV", "HP"]
DX2 = 1.0                                                              # esquema, no geografía
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7, "pdf.fonttype": 42})


def codigo(cat: str) -> str:
    c = str(cat).lower()
    if c.startswith("ve"):
        return "EV"
    if c.startswith("resid"):
        return "R"
    if c.startswith("comercial") or c.startswith("ci"):
        return "CI"
    if "bomba" in c or "calor" in c:
        return "HP"
    return c[:3].upper()


def etiquetas(fichero: str, net, buses: set[int]) -> dict[int, str]:
    try:
        p = pd.read_csv(OUT / fichero)
        print(f"\n{fichero}: categorías por nudo")
        print(p.groupby(["bus", "categoria"]).size().to_string())
        g = p.groupby("bus").categoria.apply(
            lambda s: sorted({codigo(c) for c in s}, key=lambda k: (ORDEN.index(k) if k in ORDEN else 9, k)))
        return {int(b): ", ".join(v) for b, v in g.items() if int(b) in buses}
    except (FileNotFoundError, KeyError) as e:
        print(f"\n  ({fichero}: {type(e).__name__} {e}; uso los nombres de las cargas de pandapower)")
        c = net.load.groupby("bus").name.apply(lambda s: ", ".join(n.split()[-1] for n in s))
        return {int(b): v for b, v in c.items() if int(b) in buses}


def main() -> None:
    net = pn.create_cigre_network_mv(with_der=False)
    xy = {b: tuple(json.loads(g)["coordinates"]) for b, g in net.bus.geo.items()}
    for b in (12, 13, 14):                                             # alimentador 2 desplazado: deja sitio a las etiquetas
        xy[b] = (xy[b][0] + DX2, xy[b][1])
    abiertas = set(net.switch[(net.switch.et == "l") & ~net.switch.closed].element)
    par = json.loads((OUT / "zona2_param.json").read_text())
    z1, z2 = set(range(3, 12)), {int(b) for b in par["zona"]}
    cong = {(2, 3): (2029, Z1), (12, 13): (par["congestion"]["Line 12-13"], Z2),
            (13, 14): (par["congestion"]["Line 13-14"], Z2)}
    lab = {**etiquetas("proveedores_2030.csv", net, z1), **etiquetas("proveedores_z2_2030.csv", net, z2)}
    x13, y13 = xy[13]
    x14, y14 = xy[14]
    xmax = max(x13, x14) + 3.6

    fig, ax = plt.subplots(figsize=(90 * MM, 122 * MM), constrained_layout=True)
    ax.add_patch(FancyBboxPatch((0.3, 2.3), 9.0, 9.4, boxstyle="round,pad=0.1,rounding_size=0.6",
                                fc=FONDO[Z1], ec=Z1, lw=0.8, ls="--", zorder=0))
    ax.text(0.4, 2.0, "Zone 1: buses 3–11, downstream of line 2-3", color=TXT, fontsize=6.5, va="top")
    xz = min(x13, x14) - 0.7
    ax.add_patch(FancyBboxPatch((xz, y14 - 0.9), xmax - 0.3 - xz, (y13 - y14) + 1.6,
                                boxstyle="round,pad=0.1,rounding_size=0.6", fc=FONDO[Z2], ec=Z2, lw=0.8, ls="--", zorder=0))
    ax.text(xz + 0.1, y14 - 1.2, "Zone 2: buses 13–14,\ndownstream of line 12-13", color=TXT, fontsize=6.5, va="top")

    for _, l in net.line.iterrows():
        (xa, ya), (xb, yb) = xy[l.from_bus], xy[l.to_bus]
        par_l = tuple(sorted((int(l.from_bus), int(l.to_bus))))
        if l.name in abiertas:
            ax.plot([xa, xb], [ya, yb], ":", color=GRIS, lw=0.8, zorder=1)
        elif par_l in cong:
            anio, col = cong[par_l]
            ax.plot([xa, xb], [ya, yb], "-", color=col, lw=3.0, zorder=2, solid_capstyle="butt")
            ym = 12.5 if par_l == (2, 3) else (ya + yb) / 2
            ax.text(max(xa, xb) + 0.3, ym, f"Line {par_l[0]}-{par_l[1]}, congested\nfrom {anio}",
                    color=TXT, fontsize=6.3, va="center")
        else:
            ax.plot([xa, xb], [ya, yb], "-", color="black", lw=1.1, zorder=1)
    for b in (1, 12):                                                  # transformadores 110 kV / MV
        (xa, ya), (xb, yb) = xy[0], xy[b]
        ax.plot([xa, xb], [ya, yb], "-", color="black", lw=1.1, zorder=1)
    ax.text(xy[0][0], xy[0][1] + 0.45, "110 kV", ha="center", fontsize=6.5, color=TXT)

    for b, (x, y) in xy.items():
        col = Z1 if b in z1 else Z2 if b in z2 else "white"
        ax.plot(x, y, "o", ms=5 if b else 7, mfc=col, mec="black", mew=0.8, zorder=3)
        if b == 0:
            continue
        ax.text(x - 0.25, y + 0.25, str(b), fontsize=6.5, ha="right", color=TXT)
        if b in lab:                                                   # (dx, dy, ha, va) de la etiqueta de proveedores
            dx, dy, ha, va = {3: (0.25, 0.15, "left", "bottom"), 4: (0.3, 0.0, "left", "center"),
                              7: (-0.25, -0.35, "right", "top")}.get(b, (0.25, -0.35, "left", "top"))
            ax.text(x + dx, y + dy, lab[b], fontsize=5.8, color=TXT2, ha=ha, va=va)

    b1 = Line2D([], [], marker="o", ls="", mfc=Z1, mec="black")
    b2 = Line2D([], [], marker="o", ls="", mfc=Z2, mec="black")
    l1, l2 = Line2D([], [], color=Z1, lw=3), Line2D([], [], color=Z2, lw=3)
    sw = Line2D([], [], color=GRIS, ls=":")
    ax.legend([(b1, b2), (l1, l2), sw],
              ["Bus with possible bidders (zone 1, zone 2)", "Congested line (zone 1, zone 2)", "Open switch"],
              handler_map={tuple: HandlerTuple(ndivide=None)}, loc="upper center", bbox_to_anchor=(0.5, 0.0),
              fontsize=6, frameon=False)
    ax.set_xlim(-0.2, xmax)
    ax.set_ylim(1.2, xy[0][1] + 1.0)
    ax.set_aspect("equal")
    ax.axis("off")
    SAL.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(SAL.with_suffix(".pdf"))
    fig.savefig(SAL.with_suffix(".png"), dpi=300)
    print(f"\nGuardada: {SAL.with_suffix('.pdf')}  (zona 2 = {sorted(z2)}, congestión {cong[(12, 13)][0]}/{cong[(13, 14)][0]})")


if __name__ == "__main__":
    main()
