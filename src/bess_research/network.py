"""Construcción de la red de prueba y de los perfiles temporales del escenario."""

from __future__ import annotations

import copy

import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.networks as pn
import pvlib


def build_network(scenario: dict) -> pp.pandapowerNet:
    """Devuelve la red base (sin perfiles aplicados) con la PV creada a potencia 0."""
    model = scenario["network"]["model"]
    if model != "cigre_mv":
        raise ValueError(f"Modelo de red no soportado en la demo: {model}")

    net = pn.create_cigre_network_mv(with_der=False)
    net.load["p_ref_mw"] = net.load.p_mw * scenario["network"]["load_scaling"]
    net.load["q_ref_mvar"] = net.load.q_mvar * scenario["network"]["load_scaling"]

    for bus, p_peak in scenario["pv"]["buses"].items():
        pp.create_sgen(net, bus=int(bus), p_mw=0.0, q_mvar=0.0, name=f"PV_{bus}", type="PV")
    net.sgen["p_peak_mw"] = [float(v) for v in scenario["pv"]["buses"].values()]
    return net


def build_profiles(scenario: dict) -> pd.DataFrame:
    """Perfiles horarios: factor de carga, factor de PV (pvlib, cielo despejado) y precio."""
    t = scenario["time"]
    n = int(t["horizon_hours"] / t["timestep_hours"])
    index = pd.date_range(t["date"], periods=n, freq=f"{t['timestep_hours']}h", tz=t["timezone"])

    site = scenario["site"]
    location = pvlib.location.Location(site["latitude"], site["longitude"], tz=t["timezone"],
                                       altitude=site["altitude_m"])
    # Irradiancia a mitad de cada intervalo horario
    clearsky = location.get_clearsky(index + pd.Timedelta(hours=t["timestep_hours"] / 2))
    pv_factor = (clearsky["ghi"].to_numpy() / 1000.0) * scenario["pv"]["performance_ratio"]

    profiles = pd.DataFrame(
        {
            "load_factor": np.asarray(scenario["load_profile"], dtype=float)[:n],
            "pv_factor": np.clip(pv_factor, 0.0, 1.0),
            "price_eur_mwh": np.asarray(scenario["price_eur_mwh"], dtype=float)[:n],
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
    pp.runpp(net, algorithm="nr", numba=False)


def ac_snapshot(net: pp.pandapowerNet) -> dict:
    """Magnitudes AC de interés tras un flujo de potencia ya resuelto."""
    return {
        "vm_pu": net.res_bus.vm_pu.to_numpy().copy(),
        "line_loading": net.res_line.loading_percent.to_numpy().copy(),
        "trafo_loading": net.res_trafo.loading_percent.to_numpy().copy(),
        "losses_mw": float(net.res_line.pl_mw.sum() + net.res_trafo.pl_mw.sum()),
        "p_grid_mw": float(net.res_ext_grid.p_mw.sum()),
    }
