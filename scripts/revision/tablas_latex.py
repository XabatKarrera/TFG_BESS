"""Tablas 3 y 4 del artículo en LaTeX (formato del manuscrito), generadas desde los CSV de resultados.

Uso (raíz del repo):  python scripts/revision/tablas_latex.py
Salida: results/revision/latex/tab3.tex y tab4.tex (para pegar en Overleaf en la Fase 5).

Fuentes:
  tab:3 → results/comparacion_anual/costes.csv (coste con Δ pérdidas, € de 2025).
  tab:4 → 2030: results/revision/B11/curvas.csv (nudo 10, 1 MW flexible; incluye las pérdidas del cliente);
          2050: results/articulo/mejoras.csv (flexibilidad adicional a 25 €/MWh sobre el híbrido de la tab:3;
          sin las pérdidas del cliente).
Los textos de los activos son los del manuscrito (los diseños no cambian con el IPC; se comprueba con `detalle`).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

R = Path("results")
OUT = R / "revision" / "latex"
FLEX_EUR_MWH = 25.0

CAB3 = r"""\begin{table*}[t]\centering\small
\caption{Planning alternatives: assets and equivalent annual cost for the network, including the change in losses (2025 euros).}\label{tab:3}
\setlength{\tabcolsep}{3pt}
\begin{tabular}{>{\raggedright\arraybackslash}p{0.05\linewidth}>{\raggedright\arraybackslash}p{0.16\linewidth}>{\raggedright\arraybackslash}p{0.27\linewidth}>{\raggedright\arraybackslash}p{0.09\linewidth}>{\raggedright\arraybackslash}p{0.10\linewidth}>{\raggedright\arraybackslash}p{0.11\linewidth}>{\raggedright\arraybackslash}p{0.12\linewidth}}
\toprule
\textbf{Year} & \textbf{Plan} & \textbf{Assets} & \textbf{Investment (M\euro{})} & \textbf{Annual cost (k\euro{}/yr)} & \textbf{Arbitrage revenue (k\euro{}/yr)} & \textbf{vs. reinforcement} \\
\midrule
"""
PIE = "\\bottomrule\n\\end{tabular}\n\\end{table*}\n"
ARR = r"\ensuremath{\rightarrow}"
# (año, clave, plan, activos, texto que debe aparecer en `detalle` para comprobar el diseño)
FILAS3 = [
    ("2030", "refuerzo", "Reinforcement", f"Lines 1-2, 2-3 {ARR} 150 mm\\ensuremath{{^{{2}}}}; T0-1 {ARR} 31.5 MVA", "Trafo 0-1: 25 MVA → 31.5 MVA"),
    ("2030", "baterias_plano", "Battery, network-driven", "2.9 MW / 9.5 MWh (bus 10)", "nudo 10: 2.9 MW / 9.5 MWh"),
    ("2030", "baterias", "Battery, with arbitrage", "3.2 MW / 8.5 MWh (bus 1) + 0.2 MW / 0.6 MWh (bus 5)", "nudo 1: 3.2 MW / 8.5 MWh"),
    ("2030", "baterias_hibrido", "Hybrid", f"T0-1 {ARR} 31.5 MVA + 0.24 MW / 0.48 MWh (bus 10)", "nudo 10: 0.24 MW / 0.48 MWh"),
    ("2030", "baterias_hibrido_arbitraje", "Hybrid, battery with arbitrage", "Same", "nudo 10: 0.24 MW / 0.48 MWh"),
    ("2050", "refuerzo", "Reinforcement", f"Lines 1-2, 2-3, 3-8 {ARR} 150 mm\\ensuremath{{^{{2}}}}; T0-1, T0-12 {ARR} 50 MVA", "Trafo 0-12: 25 MVA → 50 MVA"),
    ("2050", None, "Battery", r"Up to 3 \ensuremath{\times} 30 MW / 120 MWh", None),
    ("2050", None, "Hybrid with batteries", f"T0-1, T0-12 {ARR} 50 MVA + up to 3 \\ensuremath{{\\times}} 30 MW / 120 MWh", None),
    ("2050", "flex_hibrido", "Hybrid with demand reduction", None, "flexibilidad (corte): 1758 MWh/año"),
    ("2050", "flex_ve_hibrido", "Hybrid with reduction and EV shift", None, "VE desplazado: 320 MWh/año"),
]


def pct(x: float) -> str:
    s = f"{x:+.0f}\\%"
    return s.replace("-", "\\ensuremath{-}")


def tab3() -> str:
    c = pd.read_csv(R / "comparacion_anual" / "costes.csv")
    filas, ref = [], {}
    for anio, clave, plan, activos, chk in FILAS3:
        if clave is None:
            filas.append(f"{anio} & {plan} & {activos} & — & Infeasible & — & — \\\\")
            continue
        r = c[(c.anio == f"{anio}_anual") & (c.clave == clave)]
        assert len(r) == 1, f"falta {anio} {clave} en costes.csv"
        r = r.iloc[0]
        assert chk in str(r.detalle), f"{anio} {clave}: el diseño ya no es el del manuscrito ({r.detalle})"
        coste = r.coste_anual_red_eur_anio / 1e3
        arb = -r.arbitraje_eur_anio / 1e3
        es_arb = clave in ("baterias", "baterias_hibrido_arbitraje")   # solo los planes con arbitraje
        if clave == "refuerzo":
            ref[anio] = coste
            vs = "—"
        elif clave == "baterias_plano":
            vs = f"\\ensuremath{{\\times}}{coste / ref[anio]:.1f}"
        elif es_arb:
            vs = pct(100 * ((coste - arb) / ref[anio] - 1)) + " net"
        else:
            vs = pct(100 * (coste / ref[anio] - 1))
        if activos is None:
            mwh = round(r.flexibilidad_mwh_anio)
            activos = (f"T0-1, T0-12 {ARR} 50 MVA + {mwh} MWh/yr" if clave == "flex_hibrido"
                       else f"Same + {round(r.desplazamiento_ve_mwh_anio)} MWh/yr shifted")
        arb_txt = f"{arb:.1f}" if es_arb else "—"
        filas.append(f"{anio} & {plan} & {activos} & {r.inversion_eur / 1e6:.2f} & {coste:.1f} & {arb_txt} & {vs} \\\\")
    return CAB3 + "\n".join(filas) + "\n" + PIE


def tab4() -> str:
    cv = pd.read_csv(R / "revision" / "B11" / "curvas.csv")
    f30 = cv[(cv.nudo == 10) & (cv.acceso == "flexible") & (cv.mw == 1.0)].iloc[0]
    c = pd.read_csv(R / "comparacion_anual" / "costes.csv")
    base50 = c[(c.anio == "2050_anual") & (c.clave == "flex_hibrido")].iloc[0]
    ref50 = c[(c.anio == "2050_anual") & (c.clave == "refuerzo")].iloc[0].coste_anual_red_eur_anio / 1e3
    m = pd.read_csv(R / "articulo" / "mejoras.csv")
    col_esc = "escenario"
    col_mwh = next(k for k in m.columns if "flex" in k.lower() and "mwh" in k.lower())
    f0 = base50.flexibilidad_mwh_anio
    filas = [
        f"2030 & 1.0 MW flexible & Feasible & Battery {f30.bateria_mw:.2f} MW / {f30.bateria_mwh:.2f} MWh (from 0.24 / 0.48) & "
        f"{f30.hibrido_extra_keur:.1f} & {f30.hibrido_keur:.1f} / {f30.refuerzo_keur:.1f} \\\\",
        r"2030 & 1.0 MW firm & Not converged (lines at 80.7–80.9\%) & Battery \ensuremath{\ge} 4.0 MW / 16.0 MWh & — & — \\",
        r"2030 & 1.9 MW firm & Infeasible (lines up to 120\%) & Not enough with 2 \ensuremath{\times} 5 MW / 20 MWh & — & — \\",
        r"2030 & 2.2 MW flexible & Infeasible (lines up to 108\%) & Not enough with 2 \ensuremath{\times} 5 MW / 20 MWh & — & — \\",
    ]
    for esc, txt in (("hc_flex_2050_n10_flexible_0p5", "0.5 MW flexible"), ("hc_flex_2050_n10_firme_0p5", "0.5 MW firm"),
                     ("hc_flex_2050_n10_flexible_1p4", "1.4 MW flexible")):
        r = m[m[col_esc].astype(str).str.strip() == esc]
        assert len(r) == 1, f"falta {esc} en mejoras.csv"
        extra_mwh = float(r[col_mwh].iloc[0]) - f0
        extra = extra_mwh * FLEX_EUR_MWH / 1e3
        filas.append(f"2050 & {txt} & Feasible & +{extra_mwh:.0f} MWh/yr of reduction & {extra:.1f} & "
                     f"{base50.coste_anual_red_eur_anio / 1e3 + extra:.1f} / {ref50:.1f} \\\\")
    cab = r"""\begin{table*}[t]\centering\small
\caption{Hybrid plans re-optimised with a new customer at bus 10 (2025 euros). Reinforcement connects all these customers without further works. In 2030 both costs include the losses caused by the new customer (Fig.~S8); in 2050 they exclude them. Demand reduction at 25 \euro{}/MWh. Firm access of 0.9--1.0 MW does not converge (Table~S3).}\label{tab:4}
\setlength{\tabcolsep}{3pt}
\begin{tabular}{>{\raggedright\arraybackslash}p{0.15\linewidth}>{\raggedright\arraybackslash}p{0.15\linewidth}>{\raggedright\arraybackslash}p{0.15\linewidth}>{\raggedright\arraybackslash}p{0.15\linewidth}>{\raggedright\arraybackslash}p{0.15\linewidth}>{\raggedright\arraybackslash}p{0.15\linewidth}}
\toprule
\textbf{Horizon} & \textbf{New customer} & \textbf{Re-optimised hybrid} & \textbf{Additional resource} & \textbf{Additional cost (k\euro{}/yr)} & \textbf{Hybrid with customer / reinforcement (k\euro{}/yr)} \\
\midrule
"""
    return cab + "\n".join(filas) + "\n" + PIE


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for nombre, txt in (("tab3", tab3()), ("tab4", tab4())):
        (OUT / f"{nombre}.tex").write_text(txt, encoding="utf-8")
        print(f"##### {OUT / nombre}.tex\n{txt}")
