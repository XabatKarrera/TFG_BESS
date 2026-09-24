"""Validación con flujos de potencia AC completos (pandapower), hora a hora."""

from __future__ import annotations

import numpy as np
import pandapower as pp
import pandas as pd

from .network import ac_snapshot, network_at, run_ac


def ac_timeseries(net: pp.pandapowerNet, profiles: pd.DataFrame,
                  operation: pd.DataFrame | None, limits: dict) -> tuple[pd.DataFrame, np.ndarray]:
    """Flujo AC en cada hora con (o sin) las baterías operando según `operation`.

    pandapower usa convención de carga para `storage`: p_mw > 0 = carga.
    Devuelve un resumen horario y la matriz de tensiones [T, B] de los nudos de MT.
    """
    buses = net.bus.index[~net.bus.index.isin(net.ext_grid.bus)].to_numpy()
    rows, volts = [], []
    for t in range(len(profiles)):
        n = network_at(net, profiles, t)
        if operation is not None:
            op_t = operation[operation.time == profiles.index[t]]
            for _, r in op_t.iterrows():
                p = r.p_charge_mw - r.p_discharge_mw
                if abs(p) > 1e-9:
                    pp.create_storage(n, bus=int(r.bus), p_mw=p, max_e_mwh=0.0, name=f"BESS_{int(r.bus)}")
        run_ac(n)
        s = ac_snapshot(n)
        v = s["vm_pu"][buses]
        volts.append(v)
        branch = np.concatenate([s["line_loading"], s["trafo_loading"]])
        rows.append(
            {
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
        )
    return pd.DataFrame(rows), np.array(volts)
