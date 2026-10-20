"""¿Por qué el acceso flexible (tipo 0, patrón 0.1) ayuda mucho en unos nudos y poco en otros?

Carga máxima del año en cada hora local del día, sin cliente nuevo, de los elementos que
limitan la capacidad de acogida, con las horas permitidas del patrón sombreadas. Un cliente
flexible solo consume en las horas sombreadas: lo que cuenta es el margen hasta el 80 % en ellas.

Uso (raíz del repo): python scripts/analisis/horas_patron.py [--escenario refuerzo_2030_anual]
Figura en results/capacidad_acogida/horas_patron_<escenario>.png (y .pdf).
"""
from __future__ import annotations

import argparse

import matplotlib.pyplot as plt
import pandas as pd

from bess_research import plotting  # noqa: F401  (estilo común)
from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.diagnostico import diagnose
from bess_research.network import PATRONES_ACCESO, ZONA_ACCESO, build_profiles
from bess_research.plotting import INK2

CRITICO = "#d03b3b"
COLORES = ["#104281", "#3987e5", "#b8860b", "#1baf7a"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--escenario", default="refuerzo_2030_anual")
    ap.add_argument("--elementos", nargs="+", default=["Line 3-4", "Line 3-8", "Trafo 0-12"])
    ap.add_argument("--patron", default="0.1")
    args = ap.parse_args()

    sc = load_scenario(args.escenario)
    t = diagnose(sc, None)
    hora_local = pd.Series(build_profiles(sc).index.tz_convert(ZONA_ACCESO).hour)
    ramas = pd.concat([t["lineas"][["hora", "nombre", "carga_pct"]], t["trafos"][["hora", "nombre", "carga_pct"]]],
                      ignore_index=True)
    ramas["hora_local"] = hora_local.to_numpy()[ramas.hora.to_numpy()]
    limite = sc["limits"]["loading_max_percent"]

    fig, ax = plt.subplots(figsize=(8, 3.8))
    for ini, fin in PATRONES_ACCESO[args.patron]:
        ax.axvspan(ini - 0.5, fin - 0.5, color="#dff0e3", zorder=0)
    for el, color in zip(args.elementos, COLORES):
        d = ramas[ramas.nombre == el]
        if d.empty:
            print(f"aviso: no hay '{el}' en {args.escenario}")
            continue
        m = d.groupby("hora_local").carga_pct.max().reindex(range(24))
        ax.plot(m.index, m.to_numpy(), marker="o", ms=3, lw=2, color=color, label=el.replace("Line ", "Línea "))
        permitidas = m[[any(i <= h < f for i, f in PATRONES_ACCESO[args.patron]) for h in m.index]]
        print(f"{el}: máx. en horas permitidas {permitidas.max():.1f} % (margen {limite - permitidas.max():.1f} puntos); "
              f"máx. en horas prohibidas {m.drop(permitidas.index).max():.1f} %")
    ax.axhline(limite, color=CRITICO, ls="--", lw=1)
    ax.annotate(f"{limite:g} %", (23.4, limite), xytext=(0, 3), textcoords="offset points", ha="right",
                fontsize=7, color=CRITICO)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlim(-0.5, 23.5)
    ax.set_xlabel("Hora local")
    ax.set_ylabel("Carga máxima del año (%)")
    ax.set_ylim(top=max(ax.get_ylim()[1], limite + 12))   # hueco para la leyenda sobre las curvas
    ax.legend(loc="upper left", ncols=4, framealpha=0.9)
    anio = args.escenario.split("_")[1] if "_" in args.escenario else ""
    fig.suptitle(f"{anio}: carga máxima por hora del día y horas del patrón {args.patron}",
                 x=0.01, ha="left", fontsize=12, fontweight="bold")
    ax.set_title(f"Escenario {args.escenario}, sin cliente nuevo. Verde = horas en que un cliente flexible puede consumir",
                 loc="left", fontsize=8.5, color=INK2, fontweight="normal")
    fig.tight_layout()
    out = PROJECT_ROOT / "results" / "capacidad_acogida" / f"horas_patron_{args.escenario}"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out.with_suffix(".png"))
    fig.savefig(out.with_suffix(".pdf"))
    print(f"Figura en {out.with_suffix('.png').relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
