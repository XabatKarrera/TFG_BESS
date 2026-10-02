"""Construcción de la red de prueba y de los perfiles temporales del escenario."""

from __future__ import annotations

import copy

import numpy as np
import pandas as pd
import pandapower as pp
import pvlib

from .config import PROJECT_ROOT
from .network_io import load_network_csv


def build_network(scenario: dict) -> pp.pandapowerNet:
    """Devuelve la red base del escenario (sin perfiles aplicados).

    La red se carga desde la carpeta indicada en ``network.folder`` (un CSV por tabla).
    Las cargas de esos ficheros son los valores de referencia (punta) que después
    escalan los perfiles horarios. La fotovoltaica del escenario se añade encima,
    con potencia 0 hasta que se aplica el perfil de cada hora.
    """
    folder = PROJECT_ROOT / scenario["network"]["folder"]
    net = load_network_csv(folder)
    validate_scenario_buses(scenario, net, folder)

    scaling = scenario["network"].get("load_scaling", 1.0)
    net.load["p_ref_mw"] = net.load.p_mw * scaling
    net.load["q_ref_mvar"] = net.load.q_mvar * scaling

    # Generadores que ya traiga la red: su p_mw del fichero es su potencia pico
    net.sgen["p_peak_mw"] = net.sgen.p_mw.astype(float)
    for bus, p_peak in scenario.get("pv", {}).get("buses", {}).items():
        idx = pp.create_sgen(net, bus=int(bus), p_mw=0.0, q_mvar=0.0, name=f"PV_{bus}", type="PV")
        net.sgen.loc[idx, "p_peak_mw"] = float(p_peak)
    return net


def validate_scenario_buses(scenario: dict, net: pp.pandapowerNet, folder) -> None:
    """Comprueba que los nudos que cita el escenario existen y se pueden usar en esta red.

    El escenario se escribe para una red concreta: los nudos con FV (``pv.buses``) y los
    nudos candidatos a batería (``battery.candidate_buses``) son índices de ``bus.csv``.
    Si se cambia de red sin actualizarlos, aquí se detecta con un mensaje claro, en vez
    de fallar más tarde dentro de pandapower.

    Se exige que cada nudo:
    - exista en ``bus.csv`` y esté en servicio;
    - (candidatos) no sea el nudo de la red externa, donde inyectar potencia no cambia
      nada en la red de MT, y no esté repetido.
    La potencia pico de la FV debe ser un número >= 0 (MW).

    Lanza ``ValueError`` con la lista completa de problemas encontrados.
    """
    problems = []
    in_service = set(net.bus.index[net.bus.in_service.astype(bool)])
    ext_grid_buses = set(net.ext_grid.bus)

    def check_bus(bus, role):
        try:
            b = int(bus)
        except (TypeError, ValueError):
            problems.append(f"{role}: '{bus}' no es un número de nudo")
            return None
        if b not in net.bus.index:
            problems.append(f"{role}: el nudo {b} no existe en bus.csv")
        elif b not in in_service:
            problems.append(f"{role}: el nudo {b} está fuera de servicio")
        return b

    for bus, p_peak in (scenario.get("pv") or {}).get("buses", {}).items():
        check_bus(bus, "pv.buses")
        try:
            if float(p_peak) < 0:
                problems.append(f"pv.buses: potencia pico negativa en el nudo {bus} ({p_peak} MW)")
        except (TypeError, ValueError):
            problems.append(f"pv.buses: potencia pico no numérica en el nudo {bus} ('{p_peak}')")

    candidates = (scenario.get("battery") or {}).get("candidate_buses", [])
    seen = set()
    for bus in candidates:
        b = check_bus(bus, "battery.candidate_buses")
        if b is None:
            continue
        if b in ext_grid_buses:
            problems.append(f"battery.candidate_buses: el nudo {b} es el de la red externa (ext_grid)")
        if b in seen:
            problems.append(f"battery.candidate_buses: el nudo {b} está repetido")
        seen.add(b)

    if problems:
        detail = "\n  - ".join(problems)
        raise ValueError(f"El escenario no encaja con la red de {folder}:\n  - {detail}")


def read_profile_csv(path, column: str, n_steps: int, timestep_hours: float,
                     min_value: float | None = None):
    """Lee un perfil temporal desde un CSV con columnas ``hour`` y ``column``.

    ``hour`` es la hora de inicio de cada paso (0, 1, 2, ... con paso de 1 h). Se exige
    que el fichero cubra exactamente el horizonte del escenario: ni más ni menos pasos,
    sin huecos y sin valores vacíos. Así un perfil que no corresponde al escenario se
    detecta al cargarlo, en lugar de recortarse o desplazarse sin aviso.

    Devuelve un array de ``n_steps`` valores (float).
    """
    path = PROJECT_ROOT / path
    if not path.is_file():
        raise FileNotFoundError(f"No existe el fichero de perfil: {path}")
    df = pd.read_csv(path)
    for col in ("hour", column):
        if col not in df.columns:
            raise ValueError(f"{path.name}: falta la columna '{col}' (columnas: {list(df.columns)})")

    expected = np.arange(n_steps) * timestep_hours
    if len(df) != n_steps:
        raise ValueError(f"{path.name}: tiene {len(df)} filas y el escenario necesita {n_steps} "
                         f"({n_steps} pasos de {timestep_hours} h)")
    hours = pd.to_numeric(df["hour"], errors="coerce").to_numpy()
    if not np.allclose(hours, expected, equal_nan=False):
        raise ValueError(f"{path.name}: la columna 'hour' debe ser {expected[:3].tolist()}... "
                         f"(pasos consecutivos de {timestep_hours} h empezando en 0)")

    values = pd.to_numeric(df[column], errors="coerce")
    if values.isna().any():
        bad = df.loc[values.isna(), "hour"].tolist()
        raise ValueError(f"{path.name}: valores vacíos o no numéricos en '{column}' en las horas {bad}")
    if min_value is not None and (values < min_value).any():
        bad = df.loc[values < min_value, "hour"].tolist()
        raise ValueError(f"{path.name}: '{column}' debe ser >= {min_value}; falla en las horas {bad}")
    return values.to_numpy(dtype=float)


def build_profiles(scenario: dict) -> pd.DataFrame:
    """Perfiles del escenario: factor de carga y precio (desde CSV) y factor FV (pvlib).

    Los ficheros se indican en ``profiles.load`` y ``profiles.price`` del escenario.
    El factor de carga multiplica las cargas de referencia de ``load.csv`` (1.0 = referencia).
    """
    t = scenario["time"]
    n = int(t["horizon_hours"] / t["timestep_hours"])
    index = pd.date_range(t["date"], periods=n, freq=f"{t['timestep_hours']}h", tz=t["timezone"])

    files = scenario.get("profiles")
    if not files or "load" not in files or "price" not in files:
        raise ValueError("El escenario debe indicar los ficheros de perfiles en 'profiles.load' y 'profiles.price'")
    load_factor = read_profile_csv(files["load"], "load_factor", n, t["timestep_hours"], min_value=0.0)
    price = read_profile_csv(files["price"], "price_eur_mwh", n, t["timestep_hours"])

    site = scenario["site"]
    location = pvlib.location.Location(site["latitude"], site["longitude"], tz=t["timezone"],
                                       altitude=site["altitude_m"])
    # Irradiancia a mitad de cada intervalo horario
    clearsky = location.get_clearsky(index + pd.Timedelta(hours=t["timestep_hours"] / 2))
    pv_factor = (clearsky["ghi"].to_numpy() / 1000.0) * scenario["pv"]["performance_ratio"]

    profiles = pd.DataFrame(
        {
            "load_factor": load_factor,
            "pv_factor": np.clip(pv_factor, 0.0, 1.0),
            "price_eur_mwh": price,
        },
        index=index,
    )
    profiles.index.name = "time"
    return profiles


def network_at(net: pp.pandapowerNet, profiles: pd.DataFrame, t: int) -> pp.pandapowerNet:
    """Copia de la red con las cargas y la PV del instante t."""
    net_t = copy.deepcopy(net)
    row = profiles.iloc[t]
    net_t.load["p_mw"] = net_t.load.p_ref_mw * row.load_factor
    net_t.load["q_mvar"] = net_t.load.q_ref_mvar * row.load_factor
    net_t.sgen["p_mw"] = net_t.sgen.p_peak_mw * row.pv_factor
    return net_t


def run_ac(net: pp.pandapowerNet) -> None:
    """Flujo de potencia AC (Newton-Raphson). Lanza una excepción si no converge."""
    pp.runpp(net, algorithm="nr", numba=True)


def ac_snapshot(net: pp.pandapowerNet) -> dict:
    """Magnitudes AC de interés tras un flujo de potencia ya resuelto."""
    return {
        "vm_pu": net.res_bus.vm_pu.to_numpy().copy(),
        "line_loading": net.res_line.loading_percent.to_numpy().copy(),
        "trafo_loading": net.res_trafo.loading_percent.to_numpy().copy(),
        "losses_mw": float(net.res_line.pl_mw.sum() + net.res_trafo.pl_mw.sum()),
        "p_grid_mw": float(net.res_ext_grid.p_mw.sum()),
    }
