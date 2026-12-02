"""Artículo 2 · SEGAN (R3.1), versión 2: el precio de la fiabilidad.

Postproceso de los sorteos de a2_trayectoria_v2.py (no simula subastas). Corrige dos cosas de la v1:
  1) Adelantar el refuerzo tras un fallo es OPCIONAL. Se evalúan las dos políticas, fijadas ex ante:
       «sigue»    : aunque falle un año, mantiene el plan (refuerzo en T+1) y paga el coste de cada fallo;
       «adelanta» : tras el primer fallo adelanta el refuerzo, que llega en min(T+1, detección + L).
     Se informa de la mejor. Así un plazo L mayor ya no puede dar más beneficio que uno menor.
  2) El coste de un año fallido = c · E_t · φ_t (energía por encima del límite) + K_f (coste fijo: medidas de
     emergencia, maniobras, penalización regulatoria) [VERIFICAR rangos de c y K_f].

Beneficio del plan T frente a reforzar ya (VAN 2026, k€ de 2025), sorteo a sorteo:
    Σ_{t < llegada, t ≤ T} [ R_t − pago_t − fallo_t ] · (1+r)^−(t−2026)
Detección: la subasta que no casa se sabe en t−1; el fallo de entrega, en t.
φ_t = 1 si la subasta no casa, --frac-entrega si casa pero falla la entrega, 0 si cubre.

«Precio de la fiabilidad»: para cada exigencia p_min sobre la fiabilidad CONJUNTA del plan (probabilidad de
cubrir todos los años hasta T), el mejor plan que la cumple y lo que cuesta frente al óptimo sin exigencia:
    precio(p_min) = max_T E[beneficio] − max_{T: P_conj(T) ≥ p_min} E[beneficio]

Uso (segundos a minutos por caso):
    python scripts/articulo2/a2_plazo_fallo_v2.py --casos tray2_ac_n2000 tray2_ac_th1_agrresve_uno_n2000
Salida: results/articulo2/plazo_fallo2_<caso>.csv (todo), _opt.csv (óptimo por combinación) y
        _precio.csv (precio de la fiabilidad).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_trayectoria_v2 as V2  # noqa: E402
from a2_curva_fiabilidad import sin_necesidad, t0_sin_mercado  # noqa: E402

OUT = Path("results/articulo2")
P_MIN = [0.0, 0.50, 0.60, 0.70, 0.80, 0.90, 0.95]


def energias(L: pd.DataFrame, modo: str, limite: float) -> pd.Series:
    anios = sorted(L.anio.unique())
    nh, L25, _ = V2.necesidad_horaria(modo, limite, anios)
    eps = L.drop_duplicates(["anio", "sorteo"]).set_index(["anio", "sorteo"]).eps
    return pd.Series({k: float(V2.perturbar(nh[k[0]], L25, float(e), limite).sum()) for k, e in eps.items()})


def matrices(g: pd.DataFrame, E: pd.Series, col: str):
    res = g.pivot(index="sorteo", columns="anio", values="resuelve").astype(bool)
    cub = g.pivot(index="sorteo", columns="anio", values=col).astype(bool)
    pago = g.pivot(index="sorteo", columns="anio", values="pago_keur").astype(float).fillna(0.0)
    En = pd.DataFrame({t: [float(E.get((t, i), 0.0)) for i in cub.index] for t in cub.columns}, index=cub.index)
    post = (g.pivot(index="sorteo", columns="anio", values="V_mw").fillna(0.0) > 1e-6).cummax(axis=1)
    return res, cub, pago, En[cub.columns], post[cub.columns]


def evaluar(res, cub, pago, En, Post, R: pd.Series, T: int, politica: str, L_plazo: int, c: float, Kf: float,
            frac: float) -> dict:
    anios = list(cub.columns)
    plan = [t for t in anios if t <= T]
    if not plan:
        return {"T_plan": T, "anios_plan": 0, "beneficio_med_keur": 0.0, "beneficio_p05_keur": 0.0,
                "anios_fallidos_med": 0.0, "p_algun_fallo": 0.0, "recorte_mwh_med": 0.0,
                "p_cubre_T": np.nan, "p_conjunta_T": 1.0}
    k = len(plan)
    S, C = res[plan].to_numpy(bool), cub[plan].to_numpy(bool)
    P, EN = pago[plan].to_numpy(float), En[plan].to_numpy(float)
    t_arr = np.array(plan)
    dfv = (1 + V2.R_TASA) ** -(t_arr - V2.ANIO_BASE)
    Rv = R[plan].to_numpy(float)
    PO = Post[plan].to_numpy(bool)                  # antes de la primera necesidad: ni valor ni pagos ni fallos
    C = C | ~PO
    phi = np.where(C, 0.0, np.where(~S, 1.0, frac))
    en = phi * EN
    fallo = np.where(C, 0.0, c * en + Kf)
    flujo = (Rv[None, :] - np.where(S, P, 0.0) - fallo) * dfv[None, :] * PO
    activo = np.ones_like(C, dtype=bool)
    if politica == "adelanta":
        falla = ~C
        hay = falla.any(axis=1)
        j = np.where(hay, falla.argmax(axis=1), k)                      # índice del primer fallo
        det = t_arr[np.minimum(j, k - 1)] - np.where(~S[np.arange(len(S)), np.minimum(j, k - 1)], 1, 0)
        llegada = np.where(hay, np.minimum(T + 1, det + L_plazo), T + 1)
        activo = t_arr[None, :] < llegada[:, None]
    ben = (flujo * activo).sum(axis=1)
    nf = ((~C) & activo).sum(axis=1)
    return {"T_plan": T, "anios_plan": k, "beneficio_med_keur": float(ben.mean()),
            "beneficio_p05_keur": float(np.quantile(ben, 0.05)), "anios_fallidos_med": float(nf.mean()),
            "p_algun_fallo": float((nf > 0).mean()), "recorte_mwh_med": float((en * activo).sum(axis=1).mean()),
            "p_cubre_T": float(C[:, -1].mean()), "p_conjunta_T": float(C.all(axis=1).mean())}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", nargs="+", default=["tray2_ac"])
    ap.add_argument("--plazos", default="2,3")
    ap.add_argument("--costes", default="0,3,10", help="c, k€/MWh por encima del límite [VERIFICAR]")
    ap.add_argument("--fijos", default="0,10,50", help="K_f, k€ por año fallido [VERIFICAR]")
    ap.add_argument("--frac-entrega", type=float, default=0.5)
    ap.add_argument("--criterio", choices=["cubre", "cubre_tol"], default="cubre")
    a = ap.parse_args()
    R = pd.read_csv(OUT / "reserva_van.csv").set_index("anio").reserva_keur
    plazos = [int(x) for x in a.plazos.split(",")]
    costes = [float(x) for x in a.costes.split(",")]
    fijos = [float(x) for x in a.fijos.split(",")]
    pd.set_option("display.width", 220)
    for caso in a.casos:
        V2.ZONA = "z2" if caso.startswith("tray2_z2") else "z1"
        R = pd.read_csv(OUT / ("reserva_z2.csv" if caso.startswith("tray2_z2") else "reserva_van.csv")).set_index("anio").reserva_keur
        f = OUT / f"{caso}_sorteos.csv"
        if not f.exists():
            print(f"{caso}: no existe {f}; lo salto")
            continue
        Ls = pd.read_csv(f)
        modo = "lineal" if "_lineal" in caso else "ac"
        lim = float(caso.split("_lim")[1].split("_")[0]) if "_lim" in caso else 80.0
        E = energias(Ls, modo, lim)
        sin = sin_necesidad(Ls)
        filas = []
        for (cb, rg), g in Ls.groupby(["con_bateria", "regla"]):
            M = matrices(g, E, a.criterio)
            for c in costes:
                for Kf in fijos:
                    for T in range(V2.A0 - 1, int(g.anio.max()) + 1):
                        base = {"con_bateria": cb, "regla": rg, "coste_keur_mwh": c, "fijo_keur": Kf}
                        filas.append({**base, "politica": "sigue", "plazo": 0,
                                      **evaluar(*M, R, T, "sigue", 0, c, Kf, a.frac_entrega)})
                        for Lp in plazos:
                            filas.append({**base, "politica": "adelanta", "plazo": Lp,
                                          **evaluar(*M, R, T, "adelanta", Lp, c, Kf, a.frac_entrega)})
        df = pd.DataFrame(filas)
        df.round(4).to_csv(OUT / f"plazo_fallo2_{caso}.csv", index=False)
        k = ["con_bateria", "regla", "coste_keur_mwh", "fijo_keur"]
        opt = df.loc[df.groupby(k).beneficio_med_keur.idxmax()]
        opt.round(4).to_csv(OUT / f"plazo_fallo2_{caso}_opt.csv", index=False)
        pre = []
        for key, g in df.groupby(k):
            bmax = g.beneficio_med_keur.max()
            for p in P_MIN:
                ok = g[g.p_conjunta_T >= p]
                t0 = t0_sin_mercado(sin, p)
                if ok.empty:
                    continue
                r = ok.loc[ok.beneficio_med_keur.idxmax()]
                pre.append({**dict(zip(k, key)), "p_min_conjunta": p, "T_plan": int(r.T_plan),
                            "T0": t0, "anios_aplazamiento": max(int(r.T_plan) - t0, 0), "politica": r.politica,
                            "beneficio_med_keur": r.beneficio_med_keur, "precio_fiabilidad_keur": bmax - r.beneficio_med_keur,
                            "p_conjunta_T": r.p_conjunta_T})
        pre = pd.DataFrame(pre)
        pre.round(4).to_csv(OUT / f"plazo_fallo2_{caso}_precio.csv", index=False)
        print(f"\n=== {caso} (necesidad {modo}, criterio {a.criterio}, frac. entrega {a.frac_entrega})")
        sel = (~opt.con_bateria) & (opt.regla == "pay_as_bid")
        print("Óptimo sin exigencia de fiabilidad (sin batería, PAB):")
        print(opt[sel][["coste_keur_mwh", "fijo_keur", "politica", "plazo", "T_plan", "anios_plan",
                        "beneficio_med_keur", "beneficio_p05_keur", "anios_fallidos_med", "p_conjunta_T"]]
              .round(3).to_string(index=False))
        s2 = (~pre.con_bateria) & (pre.regla == "pay_as_bid")
        print("Precio de la fiabilidad (sin batería, PAB): años de aplazamiento / precio en k€")
        print(pre[s2].pivot_table(index="p_min_conjunta", columns=["coste_keur_mwh", "fijo_keur"],
                                  values=["anios_aplazamiento", "precio_fiabilidad_keur"]).round(1).to_string())
        print(f"Escrito {OUT / f'plazo_fallo2_{caso}.csv'}, _opt.csv y _precio.csv")


if __name__ == "__main__":
    main()
