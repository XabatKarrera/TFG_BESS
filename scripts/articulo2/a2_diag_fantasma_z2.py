"""Diagnóstico zona 2: horas con necesidad en el pronóstico alto (eps=+delta) y sin necesidad central."""
import re, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, "scripts/articulo2")
import a2_zona2 as Z2
import a2_trayectoria_v2 as TV
src = Path("scripts/articulo2/a2_trayectoria_v2.py").read_text()
def dflt(n, fb):
    m = re.search(r'"--%s"[^)]*default=([0-9.]+)' % n, src)
    return float(m.group(1)) if m else fb
LIM, DEL = dflt("limite", 80.0), dflt("delta", 0.2)
print(f"limite={LIM}  delta={DEL}")
anios = list(range(2029, 2038))
nh, L25, W = Z2.necesidad_horaria("ac", LIM, anios)
idx = pd.date_range("2025-01-01", periods=8760, freq="h")
li = pd.read_csv(Z2.SERIES_Z2[2030])
print("columnas lineas.csv:", list(li.columns))
pcol = next((c for c in ("p_from_mw", "p_mw", "p_from", "p_to_mw") if c in li.columns), None)
p = li[li.nombre == "Line 12-13"].sort_values("hora")[pcol].to_numpy() if pcol else None
Vref = nh[2037]["V"] > 1e-9
sref = np.sign(np.median(p[Vref])) if (p is not None and Vref.any()) else np.nan
print(f"signo de P 12-13 ({pcol}, serie 2030) en horas con necesidad central 2037: {sref:+.0f}")
for t in (2029, 2031, 2032, 2034, 2037):
    d = nh[t]; V = d["V"]
    Vup = TV.perturbar(d, L25, DEL, LIM)
    Vl0 = np.clip((d["L"] - LIM) / d["s"], 0, None)
    f = (Vup > 1e-9) & (V <= 1e-9)
    fa, fb = f & (Vl0 > 0), f & (Vl0 <= 0)
    print(f"\n== {t}: V>0 {int((V>1e-9).sum())} h | Vup>0 {int((Vup>1e-9).sum())} h | fantasma {int(f.sum())} h "
          f"(lineal>0 y AC=0: {int(fa.sum())}; bajo el límite: {int(fb.sum())}) | "
          f"max Vup fantasma {Vup[f].max() if f.any() else 0:.2f} MW | max V central {V.max():.2f} MW")
    if f.any():
        print("  meses:", dict(pd.Series(idx[f].month).value_counts().sort_index()))
        print("  horas:", dict(pd.Series(idx[f].hour).value_counts().sort_index()))
        if p is not None and not np.isnan(sref):
            print(f"  fantasma con flujo de signo contrario al de necesidad: {(np.sign(p[f]) != sref).mean():.0%}")
