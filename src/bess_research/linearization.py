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

Cálculo (rendimiento, sin cambiar el resultado):
- En cada hora se construye la red UNA vez, con un generador de inyección por candidato.
  Las perturbaciones solo cambian la potencia de ese generador y arrancan Newton-Raphson
  desde la solución anterior (``init="results"``), en lugar de copiar la red y resolver
  desde cero cada vez. Las sensibilidades coinciden con las del cálculo completo hasta la
  tolerancia de NR (test_linearization_rapida.py).
- Las horas son independientes: con ``workers > 1`` se reparten entre procesos (parallel.py).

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

from .network import ac_snapshot, check_profiles, network_at, run_ac
from .parallel import map_hours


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
    """Red de la hora t con las inyecciones de los candidatos (cálculo de referencia, lento)."""
    n = network_at(net, profiles, t)
    for j, c in enumerate(candidates):
        p = p_ref_t[j] + (extra[j] if extra is not None else 0.0)
        if abs(p) > 1e-12:
            pp.create_sgen(n, bus=c, p_mw=p, name=f"inj_{c}")
    return n


def _hour(args) -> dict:
    """Sensibilidades de una hora. Función de módulo para poder repartirla entre procesos."""
    net, profiles, t, candidates, p_ref_t, delta_mw, buses = args
    n = network_at(net, profiles, t)
    inj = [pp.create_sgen(n, bus=c, p_mw=float(p_ref_t[j]), name=f"inj_{c}") for j, c in enumerate(candidates)]
    # Punto de operación: con regulación de tomas (estado real de la red en la hora t)
    run_ac(n)
    taps = n.trafo.tap_pos.to_numpy(dtype=float).copy() if len(n.trafo) else np.zeros(0)
    s0 = ac_snapshot(n)
    lp0, lq0 = _branch_parts(s0)
    out = {"t": t, "taps": taps, "v0": s0["vm_pu"][buses], "l0": _branches(s0), "lp0": lp0, "lq0": lq0,
           "loss0": s0["losses_mw"], "pg0": s0["p_grid_mw"]}
    C, k = len(candidates), 1.0 / (2 * delta_mw)
    dv = np.zeros((len(buses), C))
    dl, dlp = np.zeros((len(out["l0"]), C)), np.zeros((len(out["l0"]), C))
    dloss, dpg = np.zeros(C), np.zeros(C)
    # Perturbaciones: misma red, tomas congeladas (run_control ya las dejó en n.trafo.tap_pos)
    for j, idx in enumerate(inj):
        snaps = []
        for sign in (+1, -1):
            n.sgen.at[idx, "p_mw"] = float(p_ref_t[j]) + sign * delta_mw
            run_ac(n, control=False, init="results")
            snaps.append(ac_snapshot(n))
        n.sgen.at[idx, "p_mw"] = float(p_ref_t[j])
        up, dn = snaps
        dv[:, j] = (up["vm_pu"][buses] - dn["vm_pu"][buses]) * k
        dl[:, j] = (_branches(up) - _branches(dn)) * k
        dlp[:, j] = (_branch_parts(up)[0] - _branch_parts(dn)[0]) * k
        dloss[j] = (up["losses_mw"] - dn["losses_mw"]) * k
        dpg[j] = (up["p_grid_mw"] - dn["p_grid_mw"]) * k
    out.update(dv=dv, dl=dl, dlp=dlp, dloss=dloss, dpg=dpg)
    return out


def linearize(net: pp.pandapowerNet, profiles: pd.DataFrame, candidates: list[int],
              delta_mw: float, p_ref: np.ndarray | None = None, workers: int = 1) -> Linearization:
    """Sensibilidades hora a hora alrededor de ``p_ref``. ``workers``: procesos en paralelo
    (1 = secuencial; 0 = tantos como núcleos). El resultado no depende de ``workers``."""
    T, C = len(profiles), len(candidates)
    p_ref = np.zeros((T, C)) if p_ref is None else np.asarray(p_ref, dtype=float)
    # Nudos de MT: se excluye el de la red externa (AT)
    buses = net.bus.index[~net.bus.index.isin(net.ext_grid.bus)].to_numpy()
    B = len(buses)
    R = len(net.line) + len(net.trafo)
    branch_names = [f"line_{i}" for i in net.line.index] + [f"trafo_{i}" for i in net.trafo.index]
    check_profiles(net, profiles)

    tasks = [(net, profiles, t, list(candidates), p_ref[t], delta_mw, buses) for t in range(T)]
    hours = map_hours(_hour, tasks, workers)

    def stack(key):
        return np.stack([h[key] for h in hours])

    taps = stack("taps") if len(net.trafo) else np.full((T, 0), np.nan)
    return Linearization(list(candidates), buses, stack("v0"), stack("dv"), stack("l0"), stack("dl"),
                         branch_names, stack("loss0"), stack("dloss"), stack("pg0"), stack("dpg"), p_ref,
                         taps, stack("lp0"), stack("dlp"), stack("lq0"))


def linear_loading(lin: Linearization, p_net: np.ndarray) -> np.ndarray:
    """% de carga [T, R] que predice el modelo lineal para una inyección neta [T, C]."""
    lp = lin.loading_p0 + np.einsum("trc,tc->tr", lin.dloading_p, np.asarray(p_net) - lin.p_ref)
    return np.hypot(lp, lin.loading_q0)
