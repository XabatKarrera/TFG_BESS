"""Artículo 2 · revisión EPSR (2.ª ronda): la subasta de 2030 con una sola reserva y θ fijo, sin tocar
a2_montecarlo.py.

  --techo van   → usa R(2030) de reserva_van.csv (38,7 k€/año) en lugar del techo estático 46,1 (R1-M5 / C9)
  --theta 1     → reserva publicada (R2-M1); --theta 0.667 → cota con reserva secreta; sin --theta = U(0, 1)
El resto de opciones se pasan tal cual a a2_montecarlo.py (--n, --agrupar, --un-agregador, --psi-max…).
Salidas: las de a2_montecarlo.py con el sufijo _van y/o _th<θ>. Uso (≈ 30 s por corrida):
  nice -n 19 python scripts/articulo2/a2_montecarlo_v2.py --techo van --theta 1 --n 5000
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_montecarlo as MC  # noqa: E402
import a2_subasta as S  # noqa: E402


def sacar(flag: str):
    if flag in sys.argv:
        i = sys.argv.index(flag)
        v = sys.argv[i + 1]
        del sys.argv[i:i + 2]
        return v
    return None


if __name__ == "__main__":
    techo, theta = sacar("--techo"), sacar("--theta")
    suf = ""
    if techo == "van":
        S.TECHO_KEUR = float(pd.read_csv("results/articulo2/reserva_van.csv").set_index("anio").reserva_keur.loc[2030])
        suf += "_van"
        print(f"Reserva única: R(2030) = {S.TECHO_KEUR:.2f} k€/año")
    if theta is not None:
        MC.RANGOS["theta"] = (float(theta), float(theta))
        suf += f"_th{theta}"
        print(f"θ fijo = {theta}")
    if suf:
        MC.SAL_SORTEOS, MC.SAL_RESUMEN, MC.SAL_SENS = (x.with_name(x.stem + suf + x.suffix)
                                                       for x in (MC.SAL_SORTEOS, MC.SAL_RESUMEN, MC.SAL_SENS))
    MC.main()
