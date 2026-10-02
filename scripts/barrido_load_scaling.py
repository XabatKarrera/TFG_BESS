"""Barrido de load_scaling para elegir la carga del escenario base.

Para cada factor de escala calcula las 24 h de flujo AC (con regulación de tomas) y
resume: carga máxima de líneas y trafos, tensión mínima y máxima, posiciones de toma
usadas y horas con alguna violación de límites. La primera fila es la referencia sin
regulación, para ver cuánto aporta el cambiador de tomas.

Uso:
    python scripts/barrido_load_scaling.py
"""

import copy
import warnings

import pandas as pd

from bess_research.config import PROJECT_ROOT, load_scenario
from bess_research.network import build_network, build_profiles, network_at, run_ac

ESCENARIO = PROJECT_ROOT / "config/scenarios/escenario_1_base.yaml"
FACTORES = (1.0, 0.95, 0.90, 0.85, 0.80)


def barrido(sc0, prof, k, regulacion=True):
    lim = sc0["limits"]
    sc = copy.deepcopy(sc0)
    sc["network"]["load_scaling"] = k
    sc["oltc"]["enabled"] = regulacion
    net = build_network(sc)
    r = dict(load_scaling=k, regulacion=regulacion, linea_max=0.0, trafo_max=0.0,
             v_min=9.0, v_max=0.0, tomas=set(), horas_con_violacion=0)
    for t in range(len(prof)):
        n = network_at(net, prof, t)
        run_ac(n)
        vm = n.res_bus.vm_pu[n.bus.in_service.astype(bool)]
        ll = n.res_line.loading_percent.max()
        lt = n.res_trafo.loading_percent.max()
        r["linea_max"] = max(r["linea_max"], ll)
        r["trafo_max"] = max(r["trafo_max"], lt)
        r["v_min"] = min(r["v_min"], vm.min())
        r["v_max"] = max(r["v_max"], vm.max())
        r["tomas"] |= set(n.trafo.tap_pos.astype(int))
        violacion = (vm.min() < lim["v_min_pu"] or vm.max() > lim["v_max_pu"]
                     or max(ll, lt) > lim["loading_max_percent"])
        r["horas_con_violacion"] += int(violacion)
    r["tomas"] = f"{min(r['tomas'])}..{max(r['tomas'])}"
    return r


def main():
    warnings.filterwarnings("ignore")
    sc0 = load_scenario(ESCENARIO)
    lim = sc0["limits"]
    prof = build_profiles(sc0)
    filas = [barrido(sc0, prof, 1.0, regulacion=False)]
    filas += [barrido(sc0, prof, k) for k in FACTORES]
    print(f"Límites: V {lim['v_min_pu']}-{lim['v_max_pu']} p.u., "
          f"carga <= {lim['loading_max_percent']} %")
    tabla = pd.DataFrame(filas).round({"linea_max": 1, "trafo_max": 1, "v_min": 3, "v_max": 3})
    print(tabla.to_string(index=False))


if __name__ == "__main__":
    main()