"""Resumen de la congestión anual de un escenario, a partir de su diagnóstico.

Uso (desde la raíz del repo, tras python -m bess_research.diagnostico --scenario ...):
    python scripts/resumen_congestion.py sin_actuar_2030_anual

Para el trafo de la subestación (trafo 0) da, por día con sobrecarga, las horas sobre
el límite, el exceso de potencia y la energía por encima del límite: el orden de
magnitud de la potencia y la energía de batería necesarias. El exceso se estima con la
potencia activa en la subestación, |P| * (1 - límite / carga)
(en valor absoluto: también cuenta la sobrecarga por exportación de FV): es una cota inferior,
porque la carga del trafo es aparente (incluye la Q).
También cuenta las horas con flujo inverso y con tensiones fuera de límites.
"""

from bess_research.config import results_dir
import sys

import pandas as pd

LIMITE = 80.0
TZ = "Europe/Madrid"


def main(nombre: str):
    d = f"{results_dir(nombre)}/diagnostico/"
    t = pd.read_csv(d + "trafos.csv")
    h = pd.read_csv(d + "horas.csv")
    n = pd.read_csv(d + "nudos.csv")
    t0 = t[t.trafo == 0].set_index("hora").sort_index()
    idx = pd.date_range("2025-01-01", periods=len(h), freq="1h", tz=TZ)

    s = pd.DataFrame({"carga": t0.carga_pct.to_numpy(), "p": h.p_subestacion_mw.to_numpy()}, index=idx)
    s["exceso_mw"] = (s.p.abs() * (1 - LIMITE / s.carga)).where(s.carga > LIMITE, 0.0)
    sob = s[s.exceso_mw > 0]
    print(f"== {nombre}")
    print(f"Trafo de la subestación: {len(sob)} h sobre el {LIMITE:.0f} % (máx. {s.carga.max():.1f} %)")
    if len(sob):
        dia = s.groupby(s.index.date).agg(horas=("exceso_mw", lambda x: (x > 0).sum()),
                                           exceso_mwh=("exceso_mw", "sum"),
                                           exceso_max_mw=("exceso_mw", "max"))
        dia = dia[dia.horas > 0]
        print(f"  días: {len(dia)} | meses: {sorted(pd.to_datetime(dia.index).month.unique().tolist())}")
        print(f"  horas del día: {sorted(sob.index.hour.unique().tolist())}")
        print(dia.describe().loc[["mean", "max"]].round(2).to_string())
        peor = dia.exceso_mwh.idxmax()
        print(f"  peor día: {peor} ({dia.loc[peor, 'horas']} h, {dia.loc[peor, 'exceso_mwh']:.1f} MWh, "
              f"{dia.loc[peor, 'exceso_max_mw']:.1f} MW)")

    inv = h[h.p_subestacion_mw < 0]
    print(f"Flujo inverso: {len(inv)} h (máx. {max(0.0, (-h.p_subestacion_mw).max()):.1f} MW exportados)")
    sub = n.groupby("hora").subtension.any().sum()
    sobre = n.groupby("hora").sobretension.any().sum()
    print(f"Tensión fuera de límites: {sub} h con subtensión, {sobre} h con sobretensión "
          f"(MT entre {h.v_min_mt_pu.min():.3f} y {h.v_max_mt_pu.max():.3f} p.u.)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
