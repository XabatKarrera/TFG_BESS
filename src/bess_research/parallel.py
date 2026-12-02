"""Reparto de cálculos independientes por hora entre procesos.

Se usa en la linealización y en la validación AC: cada hora es un flujo de cargas (o
varios) que no depende de las demás. ``workers``: 1 = secuencial (por defecto), 0 = tantos
procesos como núcleos, n = n procesos. El resultado es el mismo en todos los casos: las
horas se devuelven en orden y cada una se calcula igual (test_linearization_rapida.py).

Los procesos se arrancan con ``spawn`` (limpios: ``fork`` en un proceso con hilos de numba
o BLAS puede bloquearse) y se crean UNA vez por ejecución: arrancar uno cuesta varios
segundos (importar pandapower y compilar numba), así que se reutilizan en todas las
linealizaciones y validaciones de la ejecución.
"""

from __future__ import annotations

import atexit
import multiprocessing as mp
import os
from concurrent.futures import ProcessPoolExecutor

_POOL: ProcessPoolExecutor | None = None
_POOL_SIZE = 0


def resolve_workers(workers) -> int:
    return (os.cpu_count() or 1) if int(workers) == 0 else max(1, int(workers))


def _warm_up() -> None:
    """Importa pandapower y compila numba en el proceso nuevo con una red mínima."""
    import pandapower as pp
    net = pp.create_empty_network()
    a, b = pp.create_bus(net, 20.0), pp.create_bus(net, 20.0)
    pp.create_ext_grid(net, a)
    pp.create_line(net, a, b, 1.0, "NA2XS2Y 1x240 RM/25 12/20 kV")
    pp.create_load(net, b, 1.0)
    pp.runpp(net, numba=True)


def _pool(n: int) -> ProcessPoolExecutor:
    global _POOL, _POOL_SIZE
    if _POOL is None or _POOL_SIZE != n:
        shutdown()
        _POOL = ProcessPoolExecutor(max_workers=n, mp_context=mp.get_context("spawn"), initializer=_warm_up)
        _POOL_SIZE = n
    return _POOL


def shutdown() -> None:
    global _POOL, _POOL_SIZE
    if _POOL is not None:
        _POOL.shutdown(wait=True, cancel_futures=True)
    _POOL, _POOL_SIZE = None, 0


atexit.register(shutdown)


def map_hours(func, tasks: list, workers=1) -> list:
    n = min(resolve_workers(workers), len(tasks))
    if n <= 1:
        return [func(t) for t in tasks]
    # En lotes: pickle guarda una sola vez por lote los objetos que comparten las tareas (la red,
    # los perfiles), en lugar de serializarlos en cada hora (8760 veces con el año completo).
    chunk = max(1, len(tasks) // (4 * n))
    return list(_pool(n).map(func, tasks, chunksize=chunk))
