"""Capacidad de acogida de demanda nueva: acceso firme frente a acceso flexible.

Permisos de acceso flexibles de la demanda (CNMC, resolución de 31-07-2026, BOE-A-2026-17571):
tipo 0, patrón 0.1 (consumo permitido de 00:00 a 07:59 y de 11:00 a 17:59, hora local).

Para cada escenario, nudo y tipo de acceso busca por bisección la potencia máxima del cliente
nuevo con la que la red cumple en las 8760 h: carga <= 80 % en líneas y trafos, tensión dentro
de límites y flujo de cargas convergido. En los híbridos, la operación de la batería o de la
flexibilidad es la ya optimizada sin el cliente nuevo (no se re-optimiza: hipótesis conservadora).

Uso (raíz del repo; cada prueba es un diagnóstico AC del año, ~1 min):
    python scripts/analisis/capacidad_acogida.py                          # casos por defecto
    python scripts/analisis/capacidad_acogida.py --nudos 10 --p-max 4     # prueba rápida
Resultados en results/capacidad_acogida/capacidad.csv (se completa: los casos hechos se saltan).
"""
from __future__ import annotations

import argparse
import copy
import time

import pandas as pd

from bess_research.comparacion.datos import load_battery_results
from bess_research.config import PROJECT_ROOT, load_scenario, results_dir
from bess_research.diagnostico import diagnose

ESCENARIOS = ["baterias_hibrido_2030_anual", "refuerzo_2050_anual", "flex_hibrido_2050_anual_p25"]
SALIDA = PROJECT_ROOT / "results" / "capacidad_acogida" / "capacidad.csv"


def operacion(nombre: str):
    """Operación optimizada de baterías / flexibilidad del escenario, o None si no tiene."""
    if not (results_dir(nombre) / "design.csv").is_file():
        return None
    return load_battery_results("", nombre)[1]


def evaluar(sc: dict, op) -> tuple[bool, str]:
    """¿Cumple la red todo el año? Devuelve (cumple, qué limita o el máximo alcanzado)."""
    t = diagnose(sc, None, operation=op)
    lim = sc["limits"]
    if not t["horas"].convergido.all():
        return False, "flujo de cargas sin converger"
    ramas = pd.concat([t["lineas"][["nombre", "carga_pct"]], t["trafos"][["nombre", "carga_pct"]]],
                      ignore_index=True)           # filas únicas: idxmax devuelve una sola
    peor = ramas.loc[ramas.carga_pct.idxmax()]
    v = t["nudos"].reset_index(drop=True)
    vmin, vmax = v.loc[v.vm_pu.idxmin()], v.loc[v.vm_pu.idxmax()]
    if peor.carga_pct > lim["loading_max_percent"] + 1e-6:
        return False, f"{peor.nombre} {peor.carga_pct:.1f} %"
    if vmin.vm_pu < lim["v_min_pu"]:
        return False, f"tensión nudo {int(vmin.nudo)} {vmin.vm_pu:.3f} p.u."
    if vmax.vm_pu > lim["v_max_pu"]:
        return False, f"tensión nudo {int(vmax.nudo)} {vmax.vm_pu:.3f} p.u."
    return True, f"máx. {peor.nombre} {peor.carga_pct:.1f} %"


def capacidad(sc0: dict, op, bus: int, acceso: str, p_max: float, tol: float):
    """Bisección de la potencia máxima admisible. Devuelve (p_mw, qué limita, nº de pruebas)."""
    n = 0

    def prueba(p):
        nonlocal n
        n += 1
        sc = copy.deepcopy(sc0)
        sc["nueva_demanda"] = {"bus": bus, "p_mw": p, "acceso": acceso}
        ok, info = evaluar(sc, op)
        print(f"      P = {p:6.2f} MW -> {'cumple' if ok else 'NO cumple'} ({info})", flush=True)
        return ok, info

    ok, info = prueba(p_max)
    if ok:
        return p_max, f"≥ {p_max:g} MW (no se alcanza el límite)", n
    lo, hi, limita = 0.0, p_max, info
    while hi - lo > tol:
        mid = (lo + hi) / 2
        ok, info = prueba(mid)
        if ok:
            lo = mid
        else:
            hi, limita = mid, info
    return lo, limita, n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--escenarios", nargs="+", default=ESCENARIOS)
    ap.add_argument("--nudos", nargs="+", type=int, default=[5, 10, 12])
    ap.add_argument("--accesos", nargs="+", default=["firme", "flexible"])
    ap.add_argument("--p-max", type=float, default=10.0, help="cota superior de la búsqueda (MW)")
    ap.add_argument("--tol", type=float, default=0.1, help="precisión de la bisección (MW)")
    args = ap.parse_args()

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    hechos = pd.read_csv(SALIDA) if SALIDA.is_file() else pd.DataFrame(columns=["escenario", "nudo", "acceso"])
    for nombre in args.escenarios:
        sc0 = load_scenario(nombre)
        sc0.pop("nueva_demanda", None)
        op = operacion(nombre)
        print(f"[{nombre}] operación fija: {'sí' if op is not None else 'no'}", flush=True)
        ok, info = evaluar(sc0, op)
        print(f"  sin cliente nuevo: {'cumple' if ok else 'NO cumple'} ({info})", flush=True)
        if not ok:
            print("  la red ya no cumple sin el cliente nuevo: se salta el escenario", flush=True)
            continue
        for bus in args.nudos:
            for acceso in args.accesos:
                if ((hechos.escenario == nombre) & (hechos.nudo == bus) & (hechos.acceso == acceso)).any():
                    print(f"  nudo {bus}, {acceso}: ya hecho", flush=True)
                    continue
                print(f"  nudo {bus}, acceso {acceso}:", flush=True)
                t0 = time.time()
                p, limita, n = capacidad(sc0, op, bus, acceso, args.p_max, args.tol)
                fila = pd.DataFrame([{"escenario": nombre, "nudo": bus, "acceso": acceso, "p_max_mw": round(p, 3),
                                      "limita": limita, "pruebas": n,
                                      "minutos": round((time.time() - t0) / 60, 1)}])
                fila.to_csv(SALIDA, mode="a", header=not SALIDA.is_file(), index=False)
                hechos = pd.concat([hechos, fila], ignore_index=True)
                print(f"  => {p:.2f} MW ({limita}); {n} pruebas", flush=True)

    tabla = pd.read_csv(SALIDA).pivot_table(index=["escenario", "nudo"], columns="acceso", values="p_max_mw")
    if {"firme", "flexible"} <= set(tabla.columns):
        tabla["ganancia_mw"] = tabla.flexible - tabla.firme
    print("\nCapacidad de acogida (MW):\n" + tabla.round(2).to_string())
    print(f"\nTabla completa en {SALIDA.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
