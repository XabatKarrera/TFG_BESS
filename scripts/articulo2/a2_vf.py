"""Artículo 2 · SEGAN: ¿se mantiene la regla V/F? Flexibilidad firme F(t) = Σ fiabilidad·q de las ofertas de
demanda (sin batería), mediana sobre los sorteos, en cada zona y año; V(t) = necesidad máxima (mediana de los
sorteos). Imprime V, F y V/F por año y, si se le dan casos, V/F en el último año cubierto T* de su curva.
Uso: python scripts/articulo2/a2_vf.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_trayectoria_v2 as V2  # noqa: E402
import a2_montecarlo as MC  # noqa: E402
import a2_subasta as S  # noqa: E402
import a2_trayectoria as T  # noqa: E402

OUT = Path("results/articulo2")
CASOS = {"z1": ["tray2_2c_va_ac_n2000"], "z2": ["tray2_z2_2c_va_ws_ac_n2000"]}   # v5


def zona(z: str, n: int = 400) -> pd.DataFrame:
    V2.ZONA = z
    if z == "z2":
        import a2_zona2 as Z2
        T.PROV_2030, T.PROV_2050, T.RESERVA = Z2.PROV_Z2[2030], Z2.PROV_Z2[2050], Z2.RESERVA_Z2
    anios = list(range(2029, 2038))
    nh, L25, W = V2.necesidad_horaria("ac", 80.0, anios)
    Rser = pd.read_csv(T.RESERVA).set_index("anio").reserva_keur
    d = MC.Datos()
    P = MC.sortear(np.random.default_rng(2026), n)
    filas = []
    for t in anios:
        d.pv = T.proveedores(t)
        ve = d.pv[d.pv.categoria == "ve_hogar_libre"]
        d.n_ve = float(ve.energia_anual_mwh.sum()) * 1e3 / S.KWH_ANIO_VE
        d.p_ve = float(ve.p_min_H_mw.sum())
        V = float(nh[t]["V"].max())
        Vp = max(V, 1e-3)
        d.V, d.R, d.horas_util = Vp, float(Rser.loc[t]) / Vp, max(int((nh[t]["V"] > 0).sum()), 1)
        F = [sum(o.fiabilidad * o.q_mw for o in d.ofertas(p) if o.tipo != "BAT") for _, p in P.iterrows()]
        filas.append({"zona": z, "anio": t, "V_mw": V, "F_mw": float(np.median(F)), "V_F": V / float(np.median(F))})
    return pd.DataFrame(filas)


def main() -> None:
    tab = pd.concat([zona("z1"), zona("z2")])
    tab.round(3).to_csv(OUT / "vf_zonas.csv", index=False)
    pd.set_option("display.width", 200)
    print(tab.pivot_table(index="anio", columns="zona", values=["V_mw", "F_mw", "V_F"]).round(3).to_string())
    for z, cs in CASOS.items():
        for c in cs:
            f = OUT / f"curva_fiabilidad_{c}.csv"
            if not f.exists():
                continue
            cv = pd.read_csv(f)
            cv = cv[(~cv.con_bateria) & (cv.regla == "pay_as_bid") & (cv.criterio_cobertura == "estricto")]
            for _, r in cv.iterrows():
                Ts = int(r.T_plan)
                vf = tab[(tab.zona == z) & (tab.anio == Ts)].V_F
                print(f"{c}: p_min {r.p_min:.2f} → T* {Ts} · V/F(T*) = {float(vf.iloc[0]) if len(vf) else float('nan'):.2f}")
    print(f"Escrito {OUT / 'vf_zonas.csv'}")


if __name__ == "__main__":
    main()
