"""Linealización de la red alrededor de un punto de operación, hora a hora.

El punto de operación es el caso base (sin baterías) o, en iteraciones
posteriores, la operación de baterías de la iteración anterior (p_ref).
Para cada hora t se resuelve el flujo AC en ese punto y, para cada nudo
candidato c, dos flujos AC adicionales con una inyección de p_ref ± ΔP en c. Por diferencias
centradas se obtienen sensibilidades por MW inyectado:

    dV/dP[t, bus, c], dL_P/dP[t, rama, c], dPérdidas/dP[t, c], dPred/dP[t, c]

Regulación de tomas (tomas congeladas):
- El flujo del punto de operación se resuelve CON regulación (``run_control``), porque
  ese es el estado real de la red en esa hora. Se guarda la toma resultante de cada trafo.
- Los flujos perturbados (±ΔP) se resuelven SIN regulación y con esas tomas fijas. Si la
  toma pudiera moverse, una perturbación de ±ΔP podría hacerla saltar un escalón (1,5 %)
  y la diferencia centrada mediría ese salto, no la sensibilidad de la red.
- Por tanto, las sensibilidades son válidas mientras la toma no cambie. Si la operación
  de las baterías la hace cambiar, la validación AC (con regulación) lo detecta y la
  siguiente iteración re-linealiza alrededor del nuevo punto, con sus nuevas tomas.

Carga de las ramas (componente activa con signo):
- El % de carga de pandapower es |I| / I_max: siempre positivo. Linealizarlo falla
  cuando la batería invierte el sentido del flujo de una rama (FV a mediodía, o una
  batería que inyecta más de lo que consume su alimentador): la recta sigue bajando por
  debajo de cero mientras la carga real vuelve a subir. Con la red CIGRE y 5 MW en el
  nudo 10, el error llegaba a 160 puntos de carga.
- Por eso se descompone la carga L en una parte activa con signo y una reactiva,
  L_P = L · P / S y L_Q = L · Q / S (L² = L_P² + L_Q²), y se linealiza L_P, que pasa
  por cero de forma continua cuando el flujo se invierte. Las baterías solo inyectan P,
  así que L_Q se mantiene en su valor del punto de operación. El límite de carga queda
  |L_P| ≤ sqrt(L_max² − L_Q0²), en los dos sentidos del flujo.
- P y Q se toman en el extremo de origen de las líneas y en el lado de AT de los trafos.

Hipótesis:
- La respuesta de la red es lineal alrededor del punto de operación de cada hora.
- Solo se inyecta potencia activa (Q = 0, factor de potencia unidad).
- La parte reactiva de la carga de cada rama no cambia con las baterías.
- La toma de cada trafo es la del punto de operación (ver arriba).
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
    loading0: np.ndarray         # [T, R]  % de carga (|I|) en el punto, líneas y transformadores
    dloading: np.ndarray         # [T, R, C] derivada de |I| (no se usa en el límite: ver docstring)
    branch_names: list[str]
    losses0: np.ndarray          # [T]
    dlosses: np.ndarray          # [T, C]
    p_grid0: np.ndarray          # [T]
    dp_grid: np.ndarray          # [T, C]
    p_ref: np.ndarray            # [T, C] inyección neta de las baterías en el punto de linealización
    taps: np.ndarray | None = None        # [T, n_trafo] toma de cada trafo en el punto (congelada en ±ΔP)
    loading_p0: np.ndarray | None = None  # [T, R] parte activa con signo de la carga, L_P (%)
    dloading_p: np.ndarray | None = None  # [T, R, C] dL_P/dP (% por MW)
    loading_q0: np.ndarray | None = None  # [T, R] parte reactiva de la carga en el punto, L_Q (%)


def _branches(snap: dict) -> np.ndarray:
    return np.concatenate([snap["line_loading"], snap["trafo_loading"]])


def _branch_parts(snap: dict) -> tuple[np.ndarray, np.ndarray]:
    """Carga de cada rama separada en parte activa con signo (L_P) y reactiva (L_Q), en %."""
    load = _branches(snap)
    p = np.concatenate([snap["line_p_mw"], snap["trafo_p_mw"]])
    q = np.concatenate([snap["line_q_mvar"], snap["trafo_q_mvar"]])
    s = np.hypot(p, q)
    with np.errstate(invalid="ignore", divide="ignore"):
        lp = np.where(s > 1e-9, load * p / s, 0.0)
        lq = np.where(s > 1e-9, load * q / s, 0.0)
    return lp, lq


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
    lp0, dlp, lq0 = np.zeros((T, R)), np.zeros((T, R, C)), np.zeros((T, R))
    loss0, dloss = np.zeros(T), np.zeros((T, C))
    pg0, dpg = np.zeros(T), np.zeros((T, C))
    taps = np.full((T, len(net.trafo)), np.nan)

    for t in range(T):
        # Punto de operación: con regulación de tomas (estado real de la red en la hora t)
        base = _with_injections(net, profiles, t, candidates, p_ref[t])
        run_ac(base)
        tap_t = base.trafo.tap_pos.copy() if len(base.trafo) else None
        if tap_t is not None:
            taps[t] = tap_t.to_numpy(dtype=float)
        s0 = ac_snapshot(base)
        v0[t], l0[t] = s0["vm_pu"][buses], _branches(s0)
        lp0[t], lq0[t] = _branch_parts(s0)
        loss0[t], pg0[t] = s0["losses_mw"], s0["p_grid_mw"]

        for j, c in enumerate(candidates):
            snaps = []
            for sign in (+1, -1):
                bump = np.zeros(C)
                bump[j] = sign * delta_mw
                n = _with_injections(net, profiles, t, candidates, p_ref[t], bump)
                # Perturbación: tomas congeladas en las del punto de operación
                if tap_t is not None:
                    n.trafo["tap_pos"] = tap_t.to_numpy()
                run_ac(n, control=False)
                snaps.append(ac_snapshot(n))
            up, dn = snaps
            k = 1.0 / (2 * delta_mw)
            dv[t, :, j] = (up["vm_pu"][buses] - dn["vm_pu"][buses]) * k
            dl[t, :, j] = (_branches(up) - _branches(dn)) * k
            dlp[t, :, j] = (_branch_parts(up)[0] - _branch_parts(dn)[0]) * k
            dloss[t, j] = (up["losses_mw"] - dn["losses_mw"]) * k
            dpg[t, j] = (up["p_grid_mw"] - dn["p_grid_mw"]) * k

    return Linearization(candidates, buses, v0, dv, l0, dl, branch_names, loss0, dloss, pg0, dpg, p_ref,
                         taps, lp0, dlp, lq0)


def linear_loading(lin: Linearization, p_net: np.ndarray) -> np.ndarray:
    """% de carga [T, R] que predice el modelo lineal para una inyección neta [T, C]."""
    lp = lin.loading_p0 + np.einsum("trc,tc->tr", lin.dloading_p, np.asarray(p_net) - lin.p_ref)
    return np.hypot(lp, lin.loading_q0)
