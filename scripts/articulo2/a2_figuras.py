"""Artículo 2 · SEGAN · Fase 6.1 (v4): figuras 3–7 a partir de los CSV de results/articulo2 (no simula nada).

  Fig. 3  (a) Necesidad máxima por año, AC y lineal; (b) horas con necesidad; (c) reserva R(t); zonas 1 y 2.
  Fig. 4  (a) P(cubre) por año con IC 95 %, zona 1; (b) curva de fiabilidad: años de aplazamiento frente a p_min,
          con la banda de 4 semillas.
  Fig. 5  Precio de la fiabilidad: beneficio esperado del mejor plan frente a la fiabilidad conjunta exigida.
  Fig. 6  Poder de mercado y batería: (a) P(cubre) por año; (b) m mediano por año.
  Fig. 7  P(cubre) frente a V/F, zonas 1 y 2.
Salida: results/articulo2/figuras/fig{3..7}.{pdf,png} y fig{3..7}_datos.csv (lo que se dibuja, para la coherencia).
Uso: python scripts/articulo2/a2_figuras.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

OUT = Path("results/articulo2")
FIG = OUT / "figuras"
MM = 1 / 25.4
Z1C, Z2C = "tray2_2c_va_ac_n2000", "tray2_z2_2c_va_ws_ac_n2000"   # v5
C = {"b": "#257de0", "o": "#f47230", "a": "#00b894", "y": "#f2a600", "g": "#7a7a7a"}   # paleta validada
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "legend.fontsize": 7,
                     "xtick.labelsize": 7, "ytick.labelsize": 7, "lines.linewidth": 1.5, "lines.markersize": 4,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#e6e6e6", "grid.linewidth": 0.6, "axes.edgecolor": "#8c8c8c",
                     "font.family": "DejaVu Sans", "pdf.fonttype": 42})


def guardar(fig, n: int, datos: pd.DataFrame) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"fig{n}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"fig{n}.png", dpi=300, bbox_inches="tight")
    datos.round(4).to_csv(FIG / f"fig{n}_datos.csv", index=False)
    plt.close(fig)
    print(f"\n--- Fig. {n}: {FIG / f'fig{n}.pdf'}")
    print(datos.round(3).to_string(index=False, max_rows=60))


def sorteos(caso: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"{caso}_sorteos.csv")


def p_anual(caso: str, bat: bool, regla: str = "pay_as_bid") -> pd.DataFrame:
    L = sorteos(caso)
    L = L[(L.con_bateria == bat) & (L.regla == regla)]
    g = L.groupby("anio").agg(p=("cubre", "mean"), n=("cubre", "size"), m=("m", "median"), V=("V_mw", "median"))
    z = 1.96                                                          # IC de Wilson
    den = 1 + z ** 2 / g.n
    cen = (g.p + z ** 2 / (2 * g.n)) / den
    half = z * np.sqrt(g.p * (1 - g.p) / g.n + z ** 2 / (4 * g.n ** 2)) / den
    return g.assign(lo=cen - half, hi=cen + half).reset_index()


def curva(caso: str, bat: bool = False, regla: str = "pay_as_bid") -> pd.DataFrame:
    x = pd.read_csv(OUT / f"curva_fiabilidad_{caso}.csv")
    return x[(x.con_bateria == bat) & (x.regla == regla) & (x.criterio_cobertura == "estricto")].sort_values("p_min")


# ---------------------------------------------------------------- Fig. 3
def fig3() -> None:
    from matplotlib.lines import Line2D
    anios = range(2029, 2038)
    zonas = (("Zone 1 (line 2-3)", "necesidad_ac_trayectoria.csv", "reserva_van.csv", C["b"], "o"),
             ("Zone 2 (lines 12-13, 13-14)", "necesidad_ac_z2.csv", "reserva_z2.csv", C["o"], "s"))
    fig, (ax, bx, cx) = plt.subplots(1, 3, figsize=(140 * MM, 55 * MM))
    filas = []
    for z, fn, fr, col, mk in zonas:
        n = pd.read_csv(OUT / fn)
        d = n.groupby("anio")[["V_lin", "V_ac"]].max()
        d["horas_ac"] = n[n.V_ac > 1e-6].groupby("anio").size()
        d["horas_lin"] = n[n.V_lin > 1e-6].groupby("anio").size()
        d = d.reindex(anios).fillna(0.0)
        r = pd.read_csv(OUT / fr).groupby("anio").reserva_keur.sum()      # zona 2: suma de las líneas activas
        d["R_keur"] = r.reindex(anios)
        ax.plot(d.index, d.V_ac, "-" + mk, color=col)
        ax.plot(d.index, d.V_lin, "--" + mk, color=col, mfc="white")
        bx.plot(d.index, d.horas_ac, "-" + mk, color=col)
        cx.plot(d.index, d.R_keur.where(d.V_ac > 1e-6), "-" + mk, color=col)   # solo años con necesidad
        filas.append(d.assign(zona=z).reset_index())
    for x, tit, yl in ((ax, "(a) Maximum hourly need", "$V_t$ (MW)"),
                       (bx, "(b) Hours with need (AC)", "Hours per year"),
                       (cx, "(c) Deferral reserve", "$R_t$ (k€/yr)")):
        x.set_title(tit, loc="left")
        x.set_ylabel(yl)
        x.set_xlabel("Year")
        x.set_ylim(bottom=0)
        x.set_xticks(range(2029, 2038, 4))
    h = [Line2D([], [], color=C["b"], marker="o", label=zonas[0][0]),
         Line2D([], [], color=C["o"], marker="s", label=zonas[1][0]),
         Line2D([], [], color=C["g"], ls="-", label="AC power flow"),
         Line2D([], [], color=C["g"], ls="--", marker="o", mfc="white", label="Linear sensitivity")]
    fig.legend(handles=h, frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.1))
    fig.subplots_adjust(wspace=0.42)
    guardar(fig, 3, pd.concat(filas))


# ---------------------------------------------------------------- Fig. 4
def fig4() -> None:
    con = lambda a: a[a.V > 1e-6]                                     # solo años con necesidad
    z1, z1b = con(p_anual("tray2_2c_va_ac_n2000", False)), con(p_anual("tray2_2c_va_ac_n2000", True))
    z2, z2b = con(p_anual("tray2_z2_2c_va_ws_ac_n2000", False)), con(p_anual("tray2_z2_2c_va_ws_ac_n2000", True))
    dif = (z1.set_index("anio").p - z1b.set_index("anio").p).abs().max()
    print(f"\n  Zona 1: diferencia máxima de P(cubre) con y sin batería = {dif:.3f} (para el pie de figura)")
    cen = curva("tray2_2c_va_ac_n2000")
    sem = [curva(c) for c in (Z1C, "tray2_2c_va_ac_s2027_n2000", "tray2_2c_va_ac_s2028_n2000",
                              "tray2_2c_va_ac_s2029_n2000")
           if (OUT / f"curva_fiabilidad_{c}.csv").exists()]
    S = pd.concat(sem).groupby("p_min").anios_aplazamiento.agg(["min", "max"]).reset_index()
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(140 * MM, 62 * MM))
    for a, col, st, lab in ((z1, C["b"], "-o", "Zone 1"), (z2, C["o"], "-s", "Zone 2"),
                            (z2b, C["o"], "--s", "Zone 2 + battery")):
        if "--" not in st:
            ax.fill_between(a.anio, a.lo, a.hi, color=col, alpha=0.18, lw=0)
        ax.plot(a.anio, a.p, st, color=col, label=lab, mfc="white" if "--" in st else col)
    for pm in (0.7, 0.9):
        ax.axhline(pm, color=C["g"], lw=0.8, ls=":")
        ax.text(2036.9, pm + 0.015, f"$p_{{min}}$ = {pm:.1f}", ha="right", va="bottom", fontsize=6.5, color="#555555")
    ax.set_xlabel("Year")
    ax.set_ylabel("P(need covered)")
    ax.set_ylim(0, 1.02)
    ax.set_xticks(range(2029, 2038, 2))
    ax.set_title("(a) Coverage by year, pay-as-bid", loc="left")
    ax.legend(frameon=False, loc="lower left")
    bx.fill_between(S.p_min, S["min"], S["max"], step="mid", color=C["b"], alpha=0.18, lw=0,
                    label=f"Zone 1, range over {len(sem)} seeds")
    c2, c2b = curva(Z2C), curva(Z2C, True)
    for cv, col, ls, mk, lab, dy in ((cen, C["b"], "-", "o", "Zone 1", 0.0), (c2, C["o"], "-", "s", "Zone 2", 0.0),
                                     (c2b, C["o"], "--", "s", "Zone 2 + battery", 0.08)):
        bx.step(cv.p_min, cv.anios_aplazamiento + dy, where="mid", color=col, ls=ls, label=lab)
        bx.plot(cv.p_min, cv.anios_aplazamiento + dy, mk, color=col, mfc="white" if ls == "--" else col)
    bx.set_xlabel("Required reliability $p_{min}$")
    bx.set_ylabel("Years of deferral (vs. no market)")
    bx.set_ylim(0, 7.6)
    bx.set_title("(b) Reliability–deferral curve", loc="left")
    bx.legend(frameon=False, loc="upper right", fontsize=6)
    fig.subplots_adjust(wspace=0.32)
    D = pd.concat([z1.assign(serie="z1_sin_bat"), z1b.assign(serie="z1_con_bat"), z2.assign(serie="z2_sin_bat"),
                   z2b.assign(serie="z2_con_bat"),
                   cen[["p_min", "T0", "anios_aplazamiento", "m_van_med"]].assign(serie="curva_z1"),
                   c2[["p_min", "T0", "anios_aplazamiento", "m_van_med"]].assign(serie="curva_z2"),
                   c2b[["p_min", "T0", "anios_aplazamiento", "m_van_med"]].assign(serie="curva_z2_bat"),
                   S.rename(columns={"min": "anios_min", "max": "anios_max"}).assign(serie="semillas")])
    guardar(fig, 4, D)


# ---------------------------------------------------------------- Fig. 5
def g_precio(caso: str, bat: bool, c: float, kf: float) -> pd.DataFrame | None:
    f = OUT / f"plazo_fallo2_{caso}_precio.csv"
    if not f.exists():
        print(f"  (no existe {f.name})")
        return None
    p = pd.read_csv(f)
    q = p[(p.regla == "pay_as_bid") & (p.con_bateria == bat) & np.isclose(p.coste_keur_mwh, c) & np.isclose(p.fijo_keur, kf)]
    if q.empty:
        hay = sorted({(float(a), float(b)) for a, b in zip(p.coste_keur_mwh, p.fijo_keur)})
        print(f"  (sin filas: {caso} bat={bat} c={c} Kf={kf}; (c, Kf) disponibles: {hay})")
        return None
    return q.sort_values("p_min_conjunta")


def fig5() -> None:
    Z1, AG = "tray2_2c_va_ac_n2000", "tray2_2c_va_ac_th1_agrresve_uno_n2000"
    paneles = (
        ("(a) Cost of failure",
         [(Z1, False, 3, 10, "c = 3 k€/MWh, $K_f$ = 10 k€", C["b"], "-o", 5),
          (Z1, False, 10, 10, "c = 10 k€/MWh, $K_f$ = 10 k€", C["b"], ":^", None),
          (Z1, False, 23, 0, "c = 23 k€/MWh (VoLL), $K_f$ = 0", C["b"], "--s", -10)]),
        ("(b) Market structure",
         [(Z1, False, 3, 10, "Independent", C["b"], "-o", 5),
          (AG, False, 3, 10, "Aggr. θ = 1", C["o"], "-s", 5),
          (AG, True, 3, 10, "Aggr. θ = 1 + battery", C["a"], "--D", -10)]))
    fig, axs = plt.subplots(1, 2, figsize=(140 * MM, 62 * MM), sharey=True)
    filas = []
    for ax, (tit, sel) in zip(axs, paneles):
        puestos: list[tuple[float, float, int]] = []
        for caso, bat, c, kf, lab, col, st, dy in sel:
            p = g_precio(caso, bat, c, kf)
            if p is None:
                continue
            hueco = "--" in st or ":" in st
            ax.plot(p.p_min_conjunta, p.beneficio_med_keur, st, color=col, label=lab, mfc="white" if hueco else col)
            previo = None                                              # v5b
            for _, r in p.iterrows():                                  # año del refuerzo, solo donde cambia
                x, y, t = r.p_min_conjunta, r.beneficio_med_keur, int(r.T_plan) + 1   # año del refuerzo
                nuevo, previo = t != previo, t
                if dy is None or not nuevo or any(abs(x - a) < 0.03 and abs(y - b) < 5 and t == k for a, b, k in puestos):
                    continue
                puestos.append((x, y, t))
                ax.annotate(f"\u2019{t % 100:02d}", (x, y), textcoords="offset points", xytext=(0, dy), ha="center",
                            fontsize=5.5, color="#444444")
            filas.append(p.assign(panel=tit[:3], serie=lab))
        ax.set_xlabel("Required joint reliability of the plan")
        ax.set_title(tit, loc="left")
        ax.legend(frameon=False, loc="lower left", fontsize=6)
    axs[0].set_ylabel("Expected benefit of best plan (k€, NPV 2026)")
    axs[1].text(0.98, 0.98, "labels: reinforcement year", transform=axs[1].transAxes, ha="right", va="top",
                fontsize=5.5, color="#555555")
    axs[0].set_ylim(0, 125)
    fig.subplots_adjust(wspace=0.15)
    guardar(fig, 5, pd.concat(filas)[["panel", "serie", "p_min_conjunta", "T_plan", "anios_aplazamiento", "politica",
                                      "beneficio_med_keur", "precio_fiabilidad_keur", "p_conjunta_T"]])


# ---------------------------------------------------------------- Fig. 6
def fig6() -> None:
    IND, AG = "tray2_2c_va_ac_n2000", "tray2_2c_va_ac_th1_agrresve_uno_n2000"
    T23 = "tray2_2c_va_ac_th0.667_agrresve_uno_n2000"
    #        etiqueta (común a los dos paneles), caso, batería, regla, color, estilo, en (a), en (b)
    S_ = [("Independent providers", IND, False, "pay_as_bid", C["b"], "-o", True, True),
          ("Independent providers, uniform pricing", IND, False, "uniforme", C["b"], "--o", False, True),
          ("Aggregator θ = 2/3", T23, False, "pay_as_bid", C["y"], ":^", True, True),
          ("Aggregator θ = 1", AG, False, "pay_as_bid", C["o"], "-s", True, True),
          ("Aggregator θ = 1 + battery", AG, True, "pay_as_bid", C["a"], "--D", True, True)]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(140 * MM, 66 * MM))
    filas = []
    for lab, caso, bat, rg, col, st, en_a, en_b in S_:
        if not (OUT / f"{caso}_sorteos.csv").exists():
            print(f"  (no existe {caso}_sorteos.csv)")
            continue
        a = p_anual(caso, bat, rg)
        mfc = "white" if "--" in st or ":" in st else col
        if en_a:
            ax.plot(a.anio, a.p, st, color=col, label=lab, mfc=mfc)
        if en_b:
            b = a[a.anio <= 2034]
            bx.plot(b.anio, b.m, st, color=col, label=lab, mfc=mfc)
        filas.append(a.assign(serie=lab, regla=rg))
    ax.set_ylabel("P(need covered)")
    ax.set_title("(a) Coverage", loc="left")
    bx.set_ylabel("DSO share of deferral value $m$ (median)")
    bx.set_title("(b) Value retained by the DSO", loc="left")
    for x in (ax, bx):
        x.set_xlabel("Year")
        x.set_ylim(0, 1.02)
    ax.set_xticks(range(2029, 2038, 2))
    h, l = bx.get_legend_handles_labels()                             # (b) contiene las cinco series
    fig.legend(h, l, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.04), fontsize=6.5)
    fig.subplots_adjust(wspace=0.32)
    guardar(fig, 6, pd.concat(filas)[["serie", "regla", "anio", "p", "lo", "hi", "m", "V"]])


# ---------------------------------------------------------------- Fig. 7
def fig7() -> None:
    vf = pd.read_csv(OUT / "vf_zonas.csv")
    fig, ax = plt.subplots(figsize=(90 * MM, 65 * MM))
    filas = []
    off = {"z1": ((4, 3, "left"), (5, 3, "left")),                 # (dx, dy, ha) del primer y del último año
           "z2": ((-4, -9, "right"), (-4, 4, "right"))}
    for z, caso, lab, col, st in (("z1", "tray2_2c_va_ac_n2000", "Zone 1", C["b"], "-o"),
                                  ("z2", "tray2_z2_2c_va_ws_ac_n2000", "Zone 2", C["o"], "-s")):
        v = vf[(vf.zona == z) & (vf.V_F > 1e-3)]
        pend = np.polyfit(v.anio, v.V_F, 1)[0]
        print(f"\n  {lab}: pendiente de V/F = {pend:.3f} por año ({int(v.anio.min())}–{int(v.anio.max())})")
        a = p_anual(caso, False).merge(vf[vf.zona == z][["anio", "V_F", "F_mw"]], on="anio")
        a = a[a.V_F > 1e-3]
        ax.errorbar(a.V_F, a.p, yerr=[a.p - a.lo, a.hi - a.p], fmt=st, color=col,
                    label=f"{lab} ($V/F$ +{pend:.2f} per year)", capsize=0, elinewidth=0.8)
        for (_, r), (dx, dy, ha) in zip(a.iloc[[0, -1]].iterrows(), off[z]):
            ax.annotate(str(int(r.anio)), (r.V_F, r.p), textcoords="offset points", xytext=(dx, dy), ha=ha,
                        fontsize=6, color="#444444")
        filas.append(a.assign(zona=z, pendiente_VF=pend))
    ax.set_xlabel("Need over firm downstream flexibility, $V_t/F_t$")
    ax.set_ylabel("P(need covered), pay-as-bid")
    ax.set_ylim(0, 1.02)
    ax.set_xlim(left=0)
    ax.legend(frameon=False, loc="upper right")
    guardar(fig, 7, pd.concat(filas)[["zona", "anio", "V_F", "F_mw", "p", "lo", "hi", "pendiente_VF"]])


if __name__ == "__main__":
    for f in (fig3, fig4, fig5, fig6, fig7):
        try:
            f()
        except Exception as e:                                       # una figura rota no para las demás
            print(f"\n*** {f.__name__} falló: {type(e).__name__}: {e}")
