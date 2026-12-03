"""Graphical abstract del Artículo 1 (EPSR).

Uso (raíz del repo): python scripts/articulo/graphical_abstract.py
Salida: results/articulo/figuras/graphical_abstract.{png,pdf}

Lienzo de 13,28 × 5,31 in a 200 ppp (2656 × 1062 px, el doble del mínimo de Elsevier).
Rejilla fija: margen exterior, tres columnas con calles y una banda inferior para el mensaje.
Al final se comprueba que ningún texto se sale de su caja ni del margen, ni se solapa con otro.
"""
import itertools
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch
from matplotlib.transforms import Bbox

# ---------------------------------------------------------------- estilo
BLUE, TEAL, RED, ORANGE = "#2E6FD8", "#1FA187", "#C62828", "#E8711A"
DARK, MID, GREY, PANEL, EDGE = "#1F2937", "#4B5563", "#9CA3AF", "#F5F7FA", "#D5DAE1"
plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 11, "axes.linewidth": 0.8})

W, H = 13.28, 5.31
fig = plt.figure(figsize=(W, H), dpi=200)
fig.patch.set_facecolor("white")

# ---------------------------------------------------------------- rejilla (fracciones de la figura)
MX = 0.035                                  # margen lateral
TOP, BOT = 0.965, 0.035                     # margen superior e inferior
BAND = (BOT, 0.125)                         # banda del mensaje
Y0, Y1 = 0.17, 0.835                       # zona de contenido
GUT = 0.05                                  # calle entre columnas (lleva la flecha)
COLW = (1 - 2 * MX - 2 * GUT) / 3
X = [MX + i * (COLW + GUT) for i in range(3)]
HEAD = Y1 - 0.04                           # altura de los encabezados de columna

checks = []                                 # (artista de texto, caja que lo debe contener)


def box(x, y, w, h, fc, ec, lw=1.2, r=0.012):
    p = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                       transform=fig.transFigure, fc=fc, ec=ec, lw=lw, zorder=0)
    fig.patches.append(p)
    return (x, y, x + w, y + h)


def text(x, y, s, inside=None, **kw):
    t = fig.text(x, y, s, **kw)
    checks.append((t, inside))
    return t


def arrow(x0, x1, y):
    fig.patches.append(FancyArrowPatch((x0, y), (x1, y), transform=fig.transFigure, arrowstyle="-|>",
                                       mutation_scale=20, lw=2.2, color=GREY))


# ---------------------------------------------------------------- título
text(0.5, TOP - 0.01, "How far can distributed flexibility replace reinforcement?", ha="center", va="top",
     fontsize=24, weight="bold", color=DARK)

# ---------------------------------------------------------------- columna 1: dos tipos de congestión
c1 = (X[0], Y0, X[0] + COLW, Y1)
text(X[0] + COLW / 2, HEAD, "Two kinds of congestion", ha="center", va="center",
     fontsize=17, weight="bold", color=DARK, inside=c1)
text(X[0] + COLW / 2, HEAD - 0.065, "loading over a winter day (illustrative)", ha="center", va="center",
     fontsize=11.5, color=GREY, style="italic", inside=c1)

h = np.linspace(0, 24, 241)
short = 55 + 12 * np.sin((h - 9) / 24 * 2 * np.pi) + 34 * np.exp(-((h - 20.5) / 1.3) ** 2)
sust = 92 + 10 * np.sin((h - 9) / 24 * 2 * np.pi) + 14 * np.exp(-((h - 20) / 2.5) ** 2) \
    + 8 * np.exp(-((h - 8.5) / 1.8) ** 2)
AXW, AXGAP = 0.11, 0.035
ax_x0 = X[0] + (COLW - 2 * AXW - AXGAP) / 2
panels = [(short, "Short peak (2030)", TEAL, "a small battery\nrelieves it"),
          (sust, "Sustained (2050)", RED, "daily-cycling\nstorage fails")]
for i, (y, ttl, col, cap) in enumerate(panels):
    x = ax_x0 + i * (AXW + AXGAP)
    ax = fig.add_axes([x, 0.375, AXW, 0.235])
    ax.fill_between(h, 80, y, where=y > 80, color=RED, alpha=0.35, lw=0)
    ax.fill_between(h, y, 80, where=y < 80, color=TEAL, alpha=0.18, lw=0)
    ax.plot(h, y, color=DARK, lw=2)
    ax.axhline(80, color=DARK, ls="--", lw=1.2)
    if i == 0:
        ax.text(0.6, 84, "80% limit", fontsize=11, color=DARK)
    ax.set_ylim(20, 130)
    ax.set_xlim(0, 24)
    ax.set_xticks([0, 12, 24])
    ax.set_xticklabels(["0", "12", "24 h"], fontsize=11)
    ax.set_yticks([])
    for s_ in ("top", "right", "left"):
        ax.spines[s_].set_visible(False)
    text(x + AXW / 2, 0.665, ttl, ha="center", va="center", fontsize=13, weight="bold", color=col, inside=c1)
    text(x + AXW / 2, 0.30, cap, ha="center", va="top", fontsize=13.5, color=DARK, linespacing=1.2, inside=c1)

arrow(X[0] + COLW + 0.008, X[1] - 0.008, (Y0 + Y1) / 2)

# ---------------------------------------------------------------- columna 2: método
c2 = box(X[1], Y0, COLW, Y1 - Y0, PANEL, EDGE)
text(X[1] + COLW / 2, HEAD, "Methodology", ha="center", va="center", fontsize=17, weight="bold",
     color=DARK, inside=c2)
steps = [("AC diagnosis, 8760 h", "+ daily energy test"),
         ("Linearised MILP", "sizes flexibility, AC-validated"),
         ("Annual cost with losses", "→ ceiling price for flexibility"),
         ("Cost of new connections", "firm vs. flexible access")]
step_y = np.linspace(HEAD - 0.125, Y0 + 0.085, len(steps))
R = 0.021
for k, ((t1, t2), y) in enumerate(zip(steps, step_y)):
    cx = X[1] + 0.03
    fig.patches.append(Ellipse((cx, y + 0.02), 2 * R * H / W, 2 * R, transform=fig.transFigure,
                               color=BLUE, zorder=2))
    fig.text(cx, y + 0.02, str(k + 1), ha="center", va="center", color="white", fontsize=13,
             weight="bold", zorder=3)
    text(cx + 0.024, y + 0.02, t1, va="center", fontsize=15, weight="bold", color=DARK, inside=c2)
    text(cx + 0.024, y - 0.042, t2, va="center", fontsize=12.5, color=MID, inside=c2)

arrow(X[1] + COLW + 0.008, X[2] - 0.008, (Y0 + Y1) / 2)

# ---------------------------------------------------------------- columna 3: resultados (2 × 2)
c3 = (X[2], Y0, X[2] + COLW, Y1)
text(X[2] + COLW / 2, HEAD, "Results (CIGRE MV)", ha="center", va="center", fontsize=17,
     weight="bold", color=DARK, inside=c3)
results = [(TEAL, "−14%", "cost in 2030 with\na small battery"),
           (RED, "≈ 50%", "of peak demand\nto cut in 2050"),
           (BLUE, "×3", "hosting capacity\nwith flexible access"),
           (ORANGE, "0.5–1 MW", "one new customer\nerases the saving")]
TG = 0.014
TW = (COLW - TG) / 2
TH = (HEAD - 0.05 - Y0 - TG) / 2
for k, (col, big, small) in enumerate(results):
    xb = X[2] + (k % 2) * (TW + TG)
    yb = Y0 + (1 - k // 2) * (TH + TG)
    b = box(xb, yb, TW, TH, "white", col, lw=1.8)
    text(xb + TW / 2, yb + TH * 0.70, big, ha="center", va="center", fontsize=26 if len(big) < 6 else 21,
         weight="bold", color=col, inside=b)
    text(xb + TW / 2, yb + TH * 0.30, small, ha="center", va="center", fontsize=13, color=DARK,
         linespacing=1.2, inside=b)

# ---------------------------------------------------------------- mensaje
band = box(0.1, BAND[0], 0.8, BAND[1] - BAND[0], "#EAF2FD", BLUE, lw=1.5)
text(0.5, sum(BAND) / 2, "Flexibility can reduce reinforcement costs; it can rarely replace reinforcement.",
     ha="center", va="center", fontsize=17, weight="bold", color=DARK, inside=band)

# ---------------------------------------------------------------- comprobación de márgenes y solapes
fig.canvas.draw()
r = fig.canvas.get_renderer()
inv = fig.transFigure.inverted()
PAD = 0.006                                  # holgura mínima dentro de cada caja (fracción de figura)


def fbox(artist):
    return Bbox(inv.transform(artist.get_window_extent(r)))


errors = []
items = [(t, fbox(t), inside) for t, inside in checks]
for ax in fig.axes:                          # rótulos de los ejes también cuentan
    for lab in ax.get_xticklabels() + ax.texts:
        items.append((lab, fbox(lab), None))
for t, bb, inside in items:
    if bb.x0 < MX - 1e-3 or bb.x1 > 1 - MX + 1e-3 or bb.y0 < BOT - 1e-3 or bb.y1 > TOP + 1e-3:
        errors.append(f"fuera del margen: {t.get_text()[:40]!r} {bb.bounds}")
    if inside is not None:
        x0, y0, x1, y1 = inside
        if bb.x0 < x0 + PAD or bb.x1 > x1 - PAD or bb.y0 < y0 + PAD or bb.y1 > y1 - PAD:
            errors.append(f"se sale de su caja: {t.get_text()[:40]!r}")
for (t1, b1, _), (t2, b2, _) in itertools.combinations(items, 2):
    if b1.overlaps(b2):
        errors.append(f"solape: {t1.get_text()[:30]!r} / {t2.get_text()[:30]!r}")
if errors:
    print("\n".join(errors))
    sys.exit(1)

SALIDA = Path(__file__).resolve().parents[2] / "results" / "articulo" / "figuras"
SALIDA.mkdir(parents=True, exist_ok=True)
for ext in ("png", "pdf"):
    fig.savefig(SALIDA / f"graphical_abstract.{ext}", dpi=200, facecolor="white")
print(f"OK: {len(items)} textos dentro de márgenes y cajas, sin solapes")
