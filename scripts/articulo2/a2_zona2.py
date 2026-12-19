"""Artículo 2 · SEGAN (H2): segunda congestión, alimentador 2 de la CIGRE MV en la variante repartida (_rep).
Zona 2 = nudos aguas abajo de la 12-13 (13 y 14). V(t, h) = recorte total, repartido por demanda entre 13 y 14,
que deja AMBAS líneas (12-13 y 13-14) en el límite. Refuerzo (Art. 1, _rep): 12-13 = 905,048 k€ + 9,390 k€/año;
13-14 = 553,394 k€ + 5,741 k€/año; cada línea entra en la reserva desde el año en que se congestiona.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

OUT = Path("results/articulo2")
ESC_Z2 = {2025: Path("config/scenarios/2025/base_2025_rep.yaml"),
          2030: Path("config/scenarios/2030/sensibilidades/sin_actuar_2030_anual_rep.yaml"),
          2050: Path("config/scenarios/2050/sensibilidades/sin_actuar_2050_anual_rep.yaml")}
SERIES_Z2 = {2025: Path("results/comparacion_anual_rep/2030_anual_rep/base/lineas.csv"),
             2030: Path("results/comparacion_anual_rep/2030_anual_rep/sin_actuar/lineas.csv"),
             2050: Path("results/comparacion_anual_rep/2050_anual_rep/sin_actuar/lineas.csv")}
LINEAS = ("Line 12-13", "Line 13-14")
TRAMOS = ((12, 13), (13, 14))
CORTE = (12, 13)
REFUERZO = {"Line 12-13": (905.048, 9.390), "Line 13-14": (553.394, 5.741)}
I_ZONA1 = 669.319
NEC_AC_Z2 = OUT / "necesidad_ac_z2.csv"
PARAM_Z2 = OUT / "zona2_param.json"
PROV_Z2 = {2030: OUT / "proveedores_z2_2030.csv", 2050: OUT / "proveedores_z2_2050.csv"}
RESERVA_Z2 = OUT / "reserva_z2.csv"


def series_z2():
    out = {}
    for a, p in SERIES_Z2.items():
        if not p.exists():
            sys.exit(f"No encuentro {p}")
        li = pd.read_csv(p)
        out[a] = pd.DataFrame({n: li[li.nombre == n].sort_values("hora").carga_pct.to_numpy() for n in LINEAS})
    return out


def interp(series, t):
    a, b = (2025, 2030) if t <= 2030 else (2030, 2050)
    w = (t - a) / (b - a)
    return series[a] * (1 - w) + series[b] * w


def factor_K():
    import a2_curva_oferta_bateria as CB
    import a2_trayectoria as T
    s1 = T.buscar_series()
    acx = pd.read_parquet(CB.AC)[("sin_bess", "max_line_loading_pct")].to_numpy(float)
    return float(acx.max() / T.interp(s1, 2030).to_numpy().max())


def nudos_zona(net):
    import networkx as nx
    import pandapower.topology as top
    g = top.create_nxgraph(net, respect_switches=True)
    a, b = CORTE
    if not g.has_edge(a, b):
        sys.exit(f"No hay rama {a}-{b} en la red")
    g.remove_edge(a, b)
    return sorted(int(x) for x in nx.node_connected_component(g, b))


def anio_congestion(limite=80.0):
    ser, K = series_z2(), factor_K()
    return {n: next((t for t in range(2026, 2051) if K * interp(ser, t)[n].max() > limite), 2051) for n in LINEAS}


def ventana_z2(horas):
    idx = pd.date_range("2025-01-01", periods=8760, freq="h")
    if len(horas) == 0:
        return np.zeros(8760, bool)
    meses, hs = set(idx[horas].month), set(idx[horas].hour)
    return np.isin(idx.month, list(meses)) & np.isin(idx.hour, list(hs))


def necesidad_horaria(modo, limite, anios):
    if not PARAM_Z2.exists():
        sys.exit(f"Falta {PARAM_Z2}: ejecuta antes a2_zona2_preparar.py")
    s = float(json.loads(PARAM_Z2.read_text())["s_pct_mw"])
    ser, K = series_z2(), factor_K()
    L25 = K * ser[2025].to_numpy().max(axis=1)
    ac = pd.read_csv(NEC_AC_Z2) if modo == "ac" else None
    out, horas_nec = {}, []
    for t in anios:
        L = K * interp(ser, t).to_numpy().max(axis=1)
        Vlin = np.clip((L - limite) / s, 0, None)
        if modo == "ac":
            a = ac[ac.anio == t]
            # año sin horas candidatas: sin necesidad (V = 0)
            V = np.zeros(8760)
            V[a.hora.to_numpy()] = a.V_ac.to_numpy()
            pos = a.V_lin > 1e-6
            ratio = float((a.V_ac[pos] / a.V_lin[pos]).median()) if pos.any() else 1.0
        else:
            V, ratio = Vlin, 1.0
        horas_nec.append(np.flatnonzero(V > 1e-6))
        out[t] = {"V": V, "L": L, "s": s, "ratio_ac": ratio}
    W = ventana_z2(np.unique(np.concatenate(horas_nec)) if horas_nec else np.array([], int))
    return out, L25, W
