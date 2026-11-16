"""Perfil cargado anual 2025: perfiles REE + formas diarias de recarga de VE.

Uso (desde la raíz del repo):
    python scripts/datos/perfil_cargado_anual.py

Entradas:
  profiles/perfil_2025_anual.csv  hour (0..8759), residencial, comercial_industrial
  profiles/perfil_cargado.csv     hour (0..23), ..., columnas ve_* (formas diarias del Monte Carlo)

Salida:
  profiles/perfil_cargado_2025_anual.csv  hour, residencial, comercial_industrial, ve_*

Las columnas residencial y comercial_industrial son las del año base (el crecimiento lo
aplica demand_growth en el escenario). Cada columna ve_* repite su forma diaria según la
hora LOCAL de cada paso: el 30-03 (23 h) salta la hora 2 y el 26-10 (25 h) la repite.
La energía del VE la fija add_ev_loads sobre todo el horizonte (energy_share_residential
x energía residencial del año), así que la forma solo reparte esa energía en el tiempo.
"""
import sys as _sys
if __name__ == "__main__" and "--forzar" not in _sys.argv:
    _sys.exit("OBSOLETO: usa scripts/datos/ve_perfiles_anual.py. Este script sobrescribe "
              "profiles/perfil_cargado_2025_anual.csv con formas diarias. Para ejecutarlo igualmente: --forzar")


from pathlib import Path

import pandas as pd

ANUAL = Path("profiles/perfil_2025_anual.csv")
DIARIO = Path("profiles/perfil_cargado.csv")
SALIDA = Path("profiles/perfil_cargado_2025_anual.csv")
ANIO, TZ = 2025, "Europe/Madrid"


def main():
    anual = pd.read_csv(ANUAL)
    diario = pd.read_csv(DIARIO).set_index("hour")
    ve_cols = [c for c in diario.columns if c.startswith("ve_")]
    if len(diario) != 24 or not ve_cols:
        raise SystemExit(f"{DIARIO}: se esperaban 24 horas y columnas ve_* (hay {len(diario)} filas, {ve_cols})")

    idx = pd.date_range(f"{ANIO}-01-01", f"{ANIO + 1}-01-01", freq="1h", tz=TZ, inclusive="left")
    if len(idx) != len(anual):
        raise SystemExit(f"{ANUAL}: {len(anual)} horas, se esperaban {len(idx)}")

    hora_local = idx.hour
    out = anual.copy()
    for c in ve_cols:
        out[c] = diario[c].reindex(hora_local).to_numpy()
    out.to_csv(SALIDA, index=False)

    print(f"Guardado {SALIDA} ({len(out)} horas, columnas: {', '.join(out.columns[1:])})")
    for c in ve_cols:
        dia = diario[c].sum()
        dias = f"{out[c].sum() / dia:.1f} días" if dia > 0 else "columna nula"
        print(f"  {c:22s} suma diaria {dia:7.3f} | suma anual {out[c].sum():8.1f} ({dias})")


if __name__ == "__main__":
    main()
