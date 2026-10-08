"""Validación con flujos de potencia AC completos (pandapower), hora a hora.

Las horas son independientes: con ``workers > 1`` se reparten entre procesos
(``parallel.map_hours``); el resultado no depende del número de procesos.
"""

from __future__ import annotations

import numpy as np
import pandapower as pp
import pandas as pd

from .network import ac_snapshot, network_at, run_ac
from .parallel import map_hours


def _ac_hour(args) -> tuple[dict, np.ndarray]:
    net, profiles, t, op_t, limits, buses = args
    n = network_at(net, profiles, t)
    if op_t is not None:
        for _, r in op_t.iterrows():
            p = r.p_charge_mw - r.p_discharge_mw
            if abs(p) > 1e-9:
                pp.create_storage(n, bus=int(r.bus), p_mw=p, max_e_mwh=0.0, name=f"BESS_{int(r.bus)}")
    run_ac(n)
    s = ac_snapshot(n)
    v = s["vm_pu"][buses]
    branch = np.concatenate([s["line_loading"], s["trafo_loading"]])
    row = {
        "time": profiles.index[t],
        "v_min_pu": v.min(),
        "v_max_pu": v.max(),
        "max_line_loading_pct": s["line_loading"].max(),
        "max_trafo_loading_pct": s["trafo_loading"].max(),
        "losses_mw": s["losses_mw"],
        "p_grid_mw": s["p_grid_mw"],
        "n_voltage_violations": int(((v < limits["v_min_pu"]) | (v > limits["v_max_pu"])).sum()),
        "n_loading_violations": int((branch > limits["loading_max_percent"]).sum()),
    }
    return row, v


def ac_timeseries(net: pp.pandapowerNet, profiles: pd.DataFrame,
                  operation: pd.DataFrame | None, limits: dict,
                  workers: int = 1) -> tuple[pd.DataFrame, np.ndarray]:
    """Flujo AC en cada hora con (o sin) las baterías operando según `operation`.

    pandapower usa convención de carga para `storage`: p_mw > 0 = carga.
    Devuelve un resumen horario y la matriz de tensiones [T, B] de los nudos de MT.
    """
    buses = net.bus.index[~net.bus.index.isin(net.ext_grid.bus)].to_numpy()
    tasks = [(net, profiles, t,
              None if operation is None else operation[operation.time == profiles.index[t]],
              limits, buses) for t in range(len(profiles))]
    out = map_hours(_ac_hour, tasks, workers)
    return pd.DataFrame([r for r, _ in out]), np.array([v for _, v in out])
