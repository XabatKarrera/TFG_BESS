"""Linealización de la red alrededor de un punto de operación, hora a hora.

El punto de operación es el caso base (sin baterías) o, en iteraciones
posteriores, la operación de baterías de la iteración anterior (p_ref).
Para cada hora t se resuelve el flujo AC en ese punto y, para cada nudo
candidato c, dos flujos AC adicionales con una inyección de p_ref ± ΔP en c. Por diferencias
centradas se obtienen sensibilidades por MW inyectado:

    dV/dP[t, bus, c], dLoading/dP[t, rama, c], dPérdidas/dP[t, c], dPred/dP[t, c]

Hipótesis:
- La respuesta de la red es lineal alrededor del punto de operación de cada hora.
- Solo se inyecta potencia activa (Q = 0, factor de potencia unidad).
- Las cargas de líneas y transformadores (|I|) se linealizan igual que las tensiones;
  la aproximación empeora si un flujo cambia de sentido.
Estas hipótesis se comprueban después con flujos AC completos (validation.py).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandapower as pp
import pandas as pd

from .network import ac_snapshot, network_at, run_ac


@dataclass
class Linearization:
    candidates: list[int]
    buses: np.ndarray            # índices de nudos con límites de tensión
    v0: np.ndarray               # [T, B]
    dv: np.ndarray               # [T, B, C]
    loading0: np.ndarray         # [T, R]  (líneas y transformadores)
    dloading: np.ndarray         # [T, R, C]
    branch_names: list[str]
    losses0: np.ndarray          # [T]
    dlosses: np.ndarray          # [T, C]
    p_grid0: np.ndarray          # [T]
    dp_grid: np.ndarray          # [T, C]
    p_ref: np.ndarray            # [T, C] inyección neta de las baterías en el punto de linealización


def _branches(snap: dict) -> np.ndarray:
    return np.concatenate([snap["line_loading"], snap["trafo_loading"]])


def _with_injections(net, profiles, t, candidates, p_ref_t, extra=None):
    n = network_at(net, profiles, t)
    for j, c in enumerate(candidates):
        p = p_ref_t[j] + (extra[j] if extra is not None else 0.0)
        if abs(p) > 1e-12:
            pp.create_sgen(n, bus=c, p_mw=p, name=f"inj_{c}")
    return n


def linearize(net: pp.pandapowerNet, profiles: pd.DataFrame, candidates: list[int],
              delta_mw: float, p_ref: np.ndarray | None = None) -> Linearization:
    T, C = len(profiles), len(candidates)
    p_ref = np.zeros((T, C)) if p_ref is None else np.asarray(p_ref, dtype=float)
    # Nudos de MT: se excluye el de la red externa (AT)
    buses = net.bus.index[~net.bus.index.isin(net.ext_grid.bus)].to_numpy()
    B = len(buses)
    R = len(net.line) + len(net.trafo)
    branch_names = [f"line_{i}" for i in net.line.index] + [f"trafo_{i}" for i in net.trafo.index]

    v0, dv = np.zeros((T, B)), np.zeros((T, B, C))
    l0, dl = np.zeros((T, R)), np.zeros((T, R, C))
    loss0, dloss = np.zeros(T), np.zeros((T, C))
    pg0, dpg = np.zeros(T), np.zeros((T, C))

    for t in range(T):
        base = _with_injections(net, profiles, t, candidates, p_ref[t])
        run_ac(base)
        s0 = ac_snapshot(base)
        v0[t], l0[t] = s0["vm_pu"][buses], _branches(s0)
        loss0[t], pg0[t] = s0["losses_mw"], s0["p_grid_mw"]

        for j, c in enumerate(candidates):
            snaps = []
            for sign in (+1, -1):
                bump = np.zeros(C)
                bump[j] = sign * delta_mw
                n = _with_injections(net, profiles, t, candidates, p_ref[t], bump)
                run_ac(n)
                snaps.append(ac_snapshot(n))
            up, dn = snaps
            k = 1.0 / (2 * delta_mw)
            dv[t, :, j] = (up["vm_pu"][buses] - dn["vm_pu"][buses]) * k
            dl[t, :, j] = (_branches(up) - _branches(dn)) * k
            dloss[t, j] = (up["losses_mw"] - dn["losses_mw"]) * k
            dpg[t, j] = (up["p_grid_mw"] - dn["p_grid_mw"]) * k

    return Linearization(candidates, buses, v0, dv, l0, dl, branch_names, loss0, dloss, pg0, dpg, p_ref)
