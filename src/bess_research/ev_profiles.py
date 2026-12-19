"""Perfiles horarios de recarga del vehículo eléctrico (VE) y perfil cargado.

Genera con una simulación de Monte Carlo reproducible (semilla fija) la forma
horaria de cuatro tipos de recarga (hipótesis D6 y D7 de docs/hipotesis_escenarios.md):

- ``ve_hogar_libre``: recarga en casa nada más llegar (sin control).
- ``ve_hogar_valle``: recarga en casa programada al inicio del valle de la tarifa
  2.0TD (00-08 h).
- ``ve_hogar_gestionada``: recarga en casa gestionada (recarga inteligente), repartida
  a lo largo de todo el valle (00-08 h) en lugar de arrancar a la vez.
- ``ve_trabajo``: recarga en el lugar de trabajo al llegar por la mañana.

Cada columna está normalizada a máximo 1. La energía de cada tipo la fija el
escenario; la potencia de referencia de la carga es energía_diaria / suma(columna).

El perfil cargado (profiles/perfil_cargado.csv) = columnas del perfil base + estas
columnas de VE. Uso:

    python -m bess_research.ev_profiles
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import PROJECT_ROOT

EV_COLUMNS = ("ve_hogar_libre", "ve_hogar_valle", "ve_hogar_gestionada", "ve_trabajo")


@dataclass(frozen=True)
class EVProfileParams:
    """Parámetros de la simulación. Todos son hipótesis documentadas (D4, D7)."""
    n_vehicles: int = 10_000
    seed: int = 42
    energy_kwh: float = 6.16           # D4: 2.250 kWh/año / 365 días
    power_kw: float = 7.4              # punto de recarga doméstico monofásico de 32 A
    home_arrival_mean_h: float = 19.0  # D7: llegada a casa
    home_arrival_std_h: float = 2.0
    valley_start_h: float = 0.0        # inicio del valle 2.0TD
    valley_jitter_h: float = 1.0       # los temporizadores arrancan entre 00 y 01 h
    valley_end_h: float = 8.0          # fin del valle 2.0TD (recarga gestionada)
    work_arrival_mean_h: float = 9.0   # llegada al trabajo
    work_arrival_std_h: float = 1.0


def hourly_energy(starts: np.ndarray, duration_h: float) -> np.ndarray:
    """Horas de carga a potencia nominal que caen en cada hora 0-23 (con paso de medianoche)."""
    out = np.zeros(24)
    for s in np.mod(starts, 24.0):
        t, remaining = float(s), duration_h
        while remaining > 1e-12:
            chunk = min(remaining, np.floor(t) + 1 - t)
            out[int(np.floor(t)) % 24] += chunk
            remaining -= chunk
            t += chunk
    return out


def ev_profiles(p: EVProfileParams = EVProfileParams()) -> pd.DataFrame:
    """Columnas ``hour`` + EV_COLUMNS, cada una normalizada a máximo 1."""
    rng = np.random.default_rng(p.seed)
    duration = p.energy_kwh / p.power_kw
    starts = {
        "ve_hogar_libre": rng.normal(p.home_arrival_mean_h, p.home_arrival_std_h, p.n_vehicles),
        "ve_hogar_valle": p.valley_start_h + rng.uniform(0.0, p.valley_jitter_h, p.n_vehicles),
        # gestionada: el inicio se reparte en todo el valle para que cada carga acabe antes de su fin
        "ve_hogar_gestionada": rng.uniform(p.valley_start_h, p.valley_end_h - duration, p.n_vehicles),
        "ve_trabajo": rng.normal(p.work_arrival_mean_h, p.work_arrival_std_h, p.n_vehicles),
    }
    df = pd.DataFrame({k: hourly_energy(v, duration) for k, v in starts.items()})
    df = (df / df.max()).round(4)
    df.insert(0, "hour", range(24))
    return df


def build_loaded_profile(base_csv, out_csv, p: EVProfileParams = EVProfileParams()) -> pd.DataFrame:
    """Escribe el perfil cargado: columnas del perfil base + columnas de recarga de VE."""
    base = pd.read_csv(PROJECT_ROOT / base_csv)
    if list(base.get("hour", [])) != list(range(24)):
        raise ValueError(f"{base_csv}: la columna 'hour' debe ser 0..23 (perfil de 24 h)")
    repeated = set(base.columns) & set(EV_COLUMNS)
    if repeated:
        raise ValueError(f"{base_csv}: ya contiene columnas de VE {sorted(repeated)}")
    out = base.merge(ev_profiles(p), on="hour")
    out.to_csv(PROJECT_ROOT / out_csv, index=False)
    return out


def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="profiles/perfil_base.csv")
    parser.add_argument("--out", default="profiles/perfil_cargado.csv")
    args = parser.parse_args()
    out = build_loaded_profile(args.base, args.out)
    print(f"Escrito {args.out}: columnas {', '.join(out.columns[1:])}")
    for c in EV_COLUMNS:
        print(f"  {c}: máximo a las {int(out[c].idxmax())} h, suma = {out[c].sum():.3f} h equivalentes")


if __name__ == "__main__":
    _main()
