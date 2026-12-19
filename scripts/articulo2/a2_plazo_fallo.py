"""Artículo 2 · SEGAN (crítica R3.1): plazo de ejecución del refuerzo y coste de que falle el mercado.

Postproceso de los sorteos de a2_trayectoria_v2.py (no simula subastas). Para cada plan T (último año en que se
licita flexibilidad; refuerzo en servicio en T+1), plazo de ejecución L y coste del recorte de emergencia c:

  · Si en el año t la subasta no casa (resuelve = False), la distribuidora lo sabe en t−1; si casa pero falla
    la entrega (cubre = False), lo sabe en t. Desde que detecta el primer fallo acelera el refuerzo, que llega
    en min(T+1, detección + L). Hasta entonces sigue licitando.
  · Beneficio del plan frente a reforzar ya (VAN 2026, k€ de 2025), sorteo a sorteo:
        Σ_{t < llegada, t ≤ T} [ R_t − pago_t − c · E_t · φ_t ] · (1+r)^−(t−2026)
    E_t = energía por encima del límite en el año (MWh, de la necesidad horaria del sorteo, con su ε);
    φ_t = 1 si la subasta no casa, --frac-entrega si casa pero falla la entrega, 0 si cubre.
  · T* = argmax E[beneficio]. Se informa de la fiabilidad implícita: P(cubre) en T* (marginal) y
    P(cubrir todos los años hasta T*) (conjunta). Es la p_min «económica» que pidió R3.

Supuestos que se ven en la salida: el pago se mantiene en los años con fallo de entrega (sin penalización),
el refuerzo no puede llegar antes de detección + L, y c es el coste por MWh recortado en emergencia
(compensación por acceso flexible ≈ bajo; valor de la energía no suministrada ≈ alto) [VERIFICAR rangos].

Uso (segundos por caso):
    python scripts/articulo2/a2_plazo_fallo.py --casos tray2_ac tray2_ac_th1_agrresve_uno
    python scripts/articulo2/a2_plazo_fallo.py --casos tray2_ac --plazos 1,2,3 --costes 0.5,3,10 --frac-entrega 0.5
Salida: results/articulo2/plazo_fallo_<caso>.csv (todas las combinaciones) y _opt.csv (el óptimo).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_trayectoria_v2 as V2  # noqa: E402

OUT = Path("results/articulo2")


def energias(L: pd.DataFrame, modo: str, limite: float) -> pd.Series:
    """MWh por encima del límite en cada (año, sorteo), con el ε del sorteo."""
    anios = sorted(L.anio.unique())
    nh, L25, _ = V2.necesidad_horaria(modo, limite, anios)
    eps = L.drop_duplicates(["anio", "sorteo"]).set_index(["anio", "sorteo"]).eps
    return pd.Series({k: float(V2.perturbar(nh[k[0]], L25, float(e), limite).sum()) for k, e in eps.items()})


def evaluar(g: pd.DataFrame, E: pd.Series, R: pd.Series, col: str, L_plazo: int, c: float, frac: float,
            T: int) -> dict:
    anios = sorted(g.anio.unique())
    df = {t: (1 + V2.R_TASA) ** -(t - V2.ANIO_BASE) for t in anios}
    res = g.pivot(index="sorteo", columns="anio", values="resuelve").astype(bool)
    cub = g.pivot(index="sorteo", columns="anio", values=col).astype(bool)
    pago = g.pivot(index="sorteo", columns="anio", values="pago_keur").astype(float).fillna(0.0)
    plan = [t for t in anios if t <= T]
    ben, ens, falla = [], [], []
    for i in cub.index:
        llegada = T + 1
        b = e = 0.0
        f_any = False
        for t in plan:
            if t >= llegada:
                break
            ok_sub, ok_cub = bool(res.at[i, t]), bool(cub.at[i, t])
            phi = 0.0 if ok_cub else (1.0 if not ok_sub else frac)
            en = phi * float(E.get((t, i), 0.0))
            b += (R[t] - (pago.at[i, t] if ok_sub else 0.0) - c * en) * df[t]
            e += en
            if not ok_cub and not f_any:
                f_any = True
                deteccion = t - 1 if not ok_sub else t
                llegada = min(llegada, deteccion + L_plazo)
        ben.append(b)
        ens.append(e)
        falla.append(f_any)
    ben = np.array(ben)
    conj = cub[plan].all(axis=1).mean() if plan else 1.0
    return {"T_plan": T, "anios_aplazamiento": len(plan), "beneficio_med_keur": float(ben.mean()),
            "beneficio_p05_keur": float(np.quantile(ben, 0.05)), "p_algun_fallo": float(np.mean(falla)),
            "recorte_mwh_med": float(np.mean(ens)),
            "p_cubre_T": float(cub[T].mean()) if plan else np.nan, "p_conjunta_T": float(conj)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", nargs="+", default=["tray2_ac"])
    ap.add_argument("--plazos", default="1,2,3", help="plazo de ejecución L en años")
    ap.add_argument("--costes", default="0,0.5,3,10", help="coste del recorte de emergencia, k€/MWh [VERIFICAR]")
    ap.add_argument("--frac-entrega", type=float, default=0.5,
                    help="fracción de la energía que queda sin cubrir cuando casa pero falla la entrega")
    ap.add_argument("--criterio", choices=["cubre", "cubre_tol"], default="cubre")
    a = ap.parse_args()
    R = pd.read_csv(OUT / "reserva_van.csv").set_index("anio").reserva_keur
    plazos = [int(x) for x in a.plazos.split(",")]
    costes = [float(x) for x in a.costes.split(",")]
    pd.set_option("display.width", 220)
    for caso in a.casos:
        f = OUT / f"{caso}_sorteos.csv"
        if not f.exists():
            print(f"{caso}: no existe {f}; lo salto")
            continue
        Ls = pd.read_csv(f)
        modo = "lineal" if "_lineal" in caso else "ac"
        lim = 80.0
        if "_lim" in caso:
            lim = float(caso.split("_lim")[1].split("_")[0])
        E = energias(Ls, modo, lim)
        filas = []
        for (cb, rg), g in Ls.groupby(["con_bateria", "regla"]):
            for Lp in plazos:
                for c in costes:
                    for T in range(V2.A0 - 1, int(g.anio.max()) + 1):
                        r = evaluar(g, E, R, a.criterio, Lp, c, a.frac_entrega, T)
                        filas.append({"con_bateria": cb, "regla": rg, "plazo": Lp, "coste_keur_mwh": c, **r})
        df = pd.DataFrame(filas)
        df.round(4).to_csv(OUT / f"plazo_fallo_{caso}.csv", index=False)
        opt = df.loc[df.groupby(["con_bateria", "regla", "plazo", "coste_keur_mwh"]).beneficio_med_keur.idxmax()]
        opt.round(4).to_csv(OUT / f"plazo_fallo_{caso}_opt.csv", index=False)
        print(f"\n=== {caso} (necesidad {modo}, criterio {a.criterio}, frac. entrega {a.frac_entrega})")
        print(opt[["con_bateria", "regla", "plazo", "coste_keur_mwh", "T_plan", "anios_aplazamiento",
                   "beneficio_med_keur", "beneficio_p05_keur", "p_algun_fallo", "recorte_mwh_med",
                   "p_cubre_T", "p_conjunta_T"]].round(3).to_string(index=False))
        print(f"Escrito {OUT / f'plazo_fallo_{caso}.csv'} y _opt.csv")


if __name__ == "__main__":
    main()
