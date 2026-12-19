"""Días representativos (B7 de la revisión EPSR): selección por k-medoids de días completos.

Cada día del año es un vector con sus 24 h de todos los perfiles que mueven la red (load_*,
pv_factor, sgen_*) y del precio, normalizados por columna. Se agrupan en k grupos con
k-medoids (inicialización k-means++ con semilla fija) y de cada grupo se toma el medoide,
un día real. El peso de cada hora es el número de días que representa su día, de modo que
Σ peso · Δt = 8760 h y los costes del modelo son anuales.

Supuestos (declararlos en el artículo): días de 24 h (Δt = 1 h), sin cambio de hora; la batería
empieza y acaba cada día representativo en soc_initial (no hay acoplamiento entre días).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _matriz_diaria(profiles: pd.DataFrame) -> np.ndarray:
    cols = [c for c in profiles.columns
            if c.startswith(("load_", "sgen_")) or c in ("pv_factor", "price_eur_mwh")]
    x = profiles[cols].to_numpy(dtype=float)
    sd = x.std(axis=0)
    x = (x - x.mean(axis=0)) / np.where(sd > 0, sd, 1.0)
    n = len(profiles) // 24
    return x[: n * 24].reshape(n, 24 * len(cols))


def seleccionar(profiles: pd.DataFrame, k: int, seed: int = 0, max_iter: int = 100) -> tuple[np.ndarray, np.ndarray]:
    """Devuelve (índices de los días medoides en orden cronológico, nº de días que representa cada uno)."""
    if len(profiles) % 24:
        raise ValueError("Días representativos: el horizonte debe ser un número entero de días de 24 h")
    x = _matriz_diaria(profiles)
    n = len(x)
    if not 1 <= k <= n:
        raise ValueError(f"time.representative_days debe estar entre 1 y {n}; es {k}")
    d = np.sqrt(((x[:, None, :] - x[None, :, :]) ** 2).sum(axis=2))
    rng = np.random.default_rng(seed)
    med = [int(rng.integers(n))]
    while len(med) < k:  # k-means++ sobre las distancias
        p = d[:, med].min(axis=1) ** 2
        med.append(int(rng.choice(n, p=p / p.sum())) if p.sum() > 0 else int(rng.integers(n)))
    med = np.array(med)
    for _ in range(max_iter):
        lab = d[:, med].argmin(axis=1)
        nuevo = med.copy()
        for j in range(k):
            miembros = np.flatnonzero(lab == j)
            if len(miembros):
                nuevo[j] = miembros[d[np.ix_(miembros, miembros)].sum(axis=1).argmin()]
        if np.array_equal(nuevo, med):
            break
        med = nuevo
    lab = d[:, med].argmin(axis=1)
    pesos = np.bincount(lab, minlength=k)
    orden = np.argsort(med)
    return med[orden], pesos[orden]


def aplicar(profiles: pd.DataFrame, sc: dict) -> pd.DataFrame:
    """Si time.representative_days > 0, devuelve solo los días medoides con la columna ``weight``."""
    t = sc.get("time", {})
    k = int(t.get("representative_days", 0) or 0)
    if k <= 0:
        return profiles
    if float(t.get("timestep_hours", 1.0)) != 1.0:
        raise ValueError("Días representativos: usa time.timestep_hours = 1")
    dias, pesos = seleccionar(profiles, k, int(t.get("representative_seed", 0) or 0))
    filas = np.concatenate([np.arange(24 * dd, 24 * dd + 24) for dd in dias])
    out = profiles.iloc[filas].copy()
    out["weight"] = np.repeat(pesos.astype(float), 24)
    fechas = ", ".join(f"{profiles.index[24 * dd]:%d-%m}×{p}" for dd, p in zip(dias, pesos))
    print(f"[2] Días representativos (k-medoids, k={k}): {fechas}")
    return out
