"""Artículo 2 · revisión EPSR (B9, B5): aplazamiento con una regla de decisión explícita de la distribuidora.

Dos definiciones, sorteo a sorteo:
  'mediana' (la actual): años seguidos cubiertos desde 2029; m_VAN sobre esos años.
  'regla'   (nueva): la distribuidora planifica el refuerzo para el año siguiente a T*, el último año en que
            P(cubre) ≥ P_MIN en todos los años desde 2029 (por caso y regla de pago). Si un sorteo deja de
            cubrir antes de T*, se refuerza ese año (se pierde el resto). m_VAN = ahorro / valor planificado.
Coste de la plataforma (CoordiNet): OPEX 14,5 k€/año + TIC 265 k€ anualizada a 10 años, repartido entre n zonas.
Uso: python scripts/articulo2/a2_regla_decision.py [--p-min 0.9]
Salida: results/articulo2/rev_regla_decision.csv
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

D = Path("results/articulo2")
R_TASA, ANIO_BASE, A0 = 0.0658, 2026, 2029
OPEX, TIC, VIDA_TIC = 14.5, 265.0, 10
CASOS = {"independientes": "trayectoria_sorteos.csv",
         "un_agregador": "trayectoria_sorteos_agrresve_uno.csv",
         "agregador_bat_propia": "trayectoria_sorteos_agrbatresve_uno.csv"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--p-min", type=float, default=0.9)
    a = ap.parse_args()
    R = pd.read_csv(D / "trayectoria.csv").groupby("anio").reserva_keur.first()
    df = pd.Series((1 + R_TASA) ** -(R.index - ANIO_BASE).astype(float), index=R.index)
    plat = OPEX + TIC * R_TASA / (1 - (1 + R_TASA) ** -VIDA_TIC)      # k€/año
    filas = []
    for caso, f in CASOS.items():
        p = D / f
        if not p.exists():
            print(f"(falta {f})"); continue
        s = pd.read_csv(p)
        for (bat, regla), g in s.groupby(["con_bateria", "regla"]):
            if caso == "agregador_bat_propia" and not bat:
                continue
            g = g.pivot(index="sorteo", columns="anio", values=["resuelve", "pago_keur"])
            cub = g["resuelve"].astype(bool)
            pago = g["pago_keur"].astype(float).fillna(0.0)
            anios = cub.columns
            pc = cub.mean()
            ok = (pc >= a.p_min).cumprod().astype(bool)
            T = anios[ok.values].max() if ok.any() else A0 - 1
            for defin in ("mediana", "regla"):
                res = []
                for i in cub.index:
                    c = cub.loc[i].values
                    n = int(np.argmin(c)) if not c.all() else len(c)      # años seguidos cubiertos
                    yrs = anios[:n]
                    plan = yrs if defin == "mediana" else anios[anios <= T]
                    yrs = yrs[yrs <= plan.max()] if len(plan) else yrs[:0]
                    valor = float((R[plan] * df[plan]).sum())
                    ahorro = float(((R[yrs] - pago.loc[i, yrs]) * df[yrs]).sum())
                    cplat = float((plat * df[yrs]).sum())
                    res.append((len(yrs), valor, ahorro, cplat))
                r = pd.DataFrame(res, columns=["anios", "valor", "ahorro", "cplat"])
                r["m"] = r.ahorro / r.valor.where(r.valor > 0)
                fila = {"caso": caso, "bateria": bat, "regla": regla, "definicion": defin,
                        "T_plan": int(T) if defin == "regla" else np.nan,
                        "anios_med": r.anios.median(), "anios_p5": r.anios.quantile(.05), "anios_p95": r.anios.quantile(.95),
                        "valor_med": r.valor.median(), "ahorro_med": r.ahorro.median(), "ahorro_p5": r.ahorro.quantile(.05),
                        "m_vam_med": r.m.median(), "m_vam_p5": r.m.quantile(.05)}
                for nz in (1, 2, 3, 5, 10):
                    fila[f"m_neta_{nz}z"] = ((r.ahorro - r.cplat / nz) / r.valor).median()
                filas.append(fila)
    out = pd.DataFrame(filas).round(3)
    out.to_csv(D / "rev_regla_decision.csv", index=False)
    pd.set_option("display.width", 200)
    print(f"Plataforma: {plat:.1f} k€/año · P_min = {a.p_min}")
    cols = ["caso", "bateria", "regla", "definicion", "T_plan", "anios_med", "anios_p5", "anios_p95",
            "valor_med", "ahorro_med", "ahorro_p5", "m_vam_med", "m_vam_p5", "m_neta_1z", "m_neta_2z", "m_neta_3z", "m_neta_10z"]
    print(out[cols].to_string(index=False))


if __name__ == "__main__":
    main()
