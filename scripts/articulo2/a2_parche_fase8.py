#!/usr/bin/env python3
"""Artículo 2 · Fase 8 · dos sensibilidades pedidas por los revisores (idempotente, copias .antes_f8).

R1-1  --ventana-eps F    la ventana year-specific se construye con ε = F·δ en vez de ε = +δ
                         (F = 1 central del artículo; 0.5 = mitad; 0 = previsión central). Sufijo _vw{F}.
R2-1  --escala-costes    srad (por defecto, artículo): solo K_SRAD escala con H_t/198
                         ninguno: K_SRAD fijo en 198 h (sufijo _cn)
                         todos:   K_SRAD y las cotas de Gils escalan con H_t/198 (sufijo _ct)

Uso (desde la raíz del repo):  python scripts/articulo2/a2_parche_fase8.py
"""
import shutil
import sys
from pathlib import Path

D = Path("scripts/articulo2")
TR, MCF = D / "a2_trayectoria_v2.py", D / "a2_montecarlo.py"


def sustituir(txt: str, viejo: str, nuevo: str, nombre: str) -> str:
    n = txt.count(viejo)
    if n != 1:
        sys.exit(f"ERROR en {nombre}: el ancla aparece {n} veces:\n{viejo}")
    return txt.replace(viejo, nuevo)


for f in (TR, MCF):
    if not f.exists():
        sys.exit(f"No encuentro {f}: ejecuta desde la raíz del repo")

# ------------------------------------------------------------------ a2_montecarlo.py
m = MCF.read_text(encoding="utf-8")
if "FACTOR_GILS" in m:
    print("a2_montecarlo.py ya parcheado")
else:
    shutil.copy(MCF, MCF.with_suffix(".py.antes_f8"))
    m = sustituir(m, "C_RES_MIN: float | None = None\n",
                  "C_RES_MIN: float | None = None\n"
                  "FACTOR_GILS = 1.0   # Fase 8 (--escala-costes todos): escala las cotas de Gils con H_t/198\n",
                  "C_RES_MIN")
    m = sustituir(m, "        c_ci = self.c_ci_gils + p.u_coste_ci * (K_SRAD - self.c_ci_gils)\n",
                  "        g_ci, g_res = self.c_ci_gils * FACTOR_GILS, self.c_res_gils * FACTOR_GILS\n"
                  "        c_ci = g_ci + p.u_coste_ci * (K_SRAD - g_ci)\n", "c_ci")
    m = sustituir(m, "        c_res = lo + p.u_coste_res * (self.c_res_gils - lo)\n",
                  "        c_res = lo + p.u_coste_res * (g_res - lo)\n", "c_res")
    MCF.write_text(m, encoding="utf-8")
    print("a2_montecarlo.py parcheado (FACTOR_GILS)")

# ------------------------------------------------------------------ a2_trayectoria_v2.py
t = TR.read_text(encoding="utf-8")
if "--ventana-eps" in t:
    print("a2_trayectoria_v2.py ya parcheado")
else:
    shutil.copy(TR, TR.with_suffix(".py.antes_f8"))
    t = sustituir(t, '    ap.add_argument("--ventana-horizonte",',
                  '    ap.add_argument("--ventana-eps", type=float, default=1.0,\n'
                  '                    help="Fase 8: la ventana se construye con ε = F·δ (1 = +δ; 0 = previsión central; sufijo _vw)")\n'
                  '    ap.add_argument("--escala-costes", choices=["srad", "ninguno", "todos"], default="srad",\n'
                  '                    help="Fase 8: qué costes escalan con H_t/198 (ninguno → _cn; todos → _ct)")\n'
                  '    ap.add_argument("--ventana-horizonte",', "argparse")
    t = sustituir(t, '("_ws" if a.zona == "z2" and not a.ventana_horizonte else "")',
                  '("_ws" if a.zona == "z2" and not a.ventana_horizonte else "")'
                  ' + (f"_vw{a.ventana_eps:g}" if a.ventana_eps != 1 else "")'
                  ' + {"srad": "", "ninguno": "_cn", "todos": "_ct"}[a.escala_costes]', "sufijo")
    t = sustituir(t, "            Vup = perturbar(nh[t], L25, a.delta, a.limite)\n",
                  "            Vup = perturbar(nh[t], L25, a.delta * a.ventana_eps, a.limite)\n", "Vup")
    t = sustituir(t, "            MC.K_SRAD = S.SRAD_EUR_MW_H * int(Wt.sum()) / 1e3\n",
                  "            if a.escala_costes != \"ninguno\":\n"
                  "                MC.K_SRAD = S.SRAD_EUR_MW_H * int(Wt.sum()) / 1e3\n"
                  "            if a.escala_costes == \"todos\":\n"
                  "                MC.FACTOR_GILS = int(Wt.sum()) / S.HORAS_VENTANA\n", "K_SRAD")
    t = sustituir(t, '                  "K_SRAD_keur_mw": round(MC.K_SRAD, 3)}',
                  '                  "K_SRAD_keur_mw": round(MC.K_SRAD, 3), "factor_gils": round(MC.FACTOR_GILS, 3)}',
                  "vt")
    TR.write_text(t, encoding="utf-8")
    print("a2_trayectoria_v2.py parcheado (--ventana-eps, --escala-costes)")

print("OK. Copias en *.py.antes_f8")
