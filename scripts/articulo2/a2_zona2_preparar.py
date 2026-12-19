"""Artículo 2 · SEGAN (H2): prepara la zona 2 (alimentador 2, variante repartida). Minutos.

  1) Diagnóstico: años en que se congestionan 12-13 y 13-14; nudos de la zona.
  2) Sensibilidad lineal s (%/MW): en las 20 horas de más carga de 2050, cuánto baja la carga de la línea que
     manda (máx. de 12-13 y 13-14) al recortar 0,05 MW repartidos por demanda en la zona → mediana.
  3) Proveedores por nudo y categoría (como a2_proveedores_2030.py) en los escenarios _rep de 2030 y 2050, con
     la demanda en la hora de máxima carga de la zona de cada escenario.
  4) Reserva R(t) = Σ_líneas congestionadas [I·r/(1+r) + O&M] − ΔP(t)·I_activa/I_zona1 (las pérdidas evitadas
     se escalan desde la zona 1: aproximación, va como limitación).
Salidas: results/articulo2/zona2_param.json, proveedores_z2_{2030,2050}.csv, reserva_z2.csv.
Uso: nice -n 19 python scripts/articulo2/a2_zona2_preparar.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_zona2 as Z  # noqa: E402
import a2_necesidad_ac as A  # noqa: E402
import bess_research.network as N  # noqa: E402
from bess_research.config import load_scenario  # noqa: E402
from a2_proveedores_2030 import asegurar_ve_y_crecimiento  # noqa: E402

R_TASA = 0.0658


def main() -> None:
    for p in Z.ESC_Z2.values():
        if not p.exists():
            sys.exit(f"No existe {p}")
    ser, K = Z.series_z2(), Z.factor_K()
    cong = Z.anio_congestion()
    activ = {"Line 12-13": 2026, "Line 13-14": Z.anio_congestion(78.0)["Line 13-14"]}
    print(f"K = {K:.4f} · primer año por encima del 80 % (lineal): {cong}")

    # ---- 2) sensibilidad s en 2050
    net50, prof50 = A.preparar(Z.ESC_Z2[2050], 31.5)
    zona = Z.nudos_zona(net50)
    print(f"Zona 2 (aguas abajo de 12-13): nudos {zona}")
    L50 = K * ser[2050].to_numpy().max(axis=1)
    top = np.argsort(-L50)[:20]
    n_ref = N.network_at(net50, prof50, int(top[0]))
    lA, lB = (A.linea(n_ref, *tr) for tr in Z.TRAMOS)
    sens = []
    for h in top:
        n0 = N.network_at(net50, prof50, int(h))
        a0, b0, _ = A.correr(n0, None, lA, lB)
        a1, b1, _ = A.correr(n0, A.reparto(n0, zona, 0.05), lA, lB)
        sens.append((max(a0, b0) - max(a1, b1)) / 0.05)
    s = float(np.median([x for x in sens if x > 0]))
    print(f"s = {s:.2f} %/MW (mediana de 20 horas; rango {min(sens):.2f}–{max(sens):.2f}) · zona 1: 19,55")

    # ---- 3) proveedores
    for anio in (2030, 2050):
        cfg = load_scenario(Z.ESC_Z2[anio])
        net = N.build_network(cfg)
        prof = N.build_profiles(cfg)
        asegurar_ve_y_crecimiento(net, cfg, prof)
        hp = int(np.argmax(ser[anio].to_numpy().max(axis=1)))
        cats = sorted(net.load.categoria.astype(str).str.strip().unique())
        filas = []
        for b in Z.nudos_zona(net):
            for c in cats:
                sel = (net.load.bus == b) & (net.load.categoria.astype(str).str.strip() == c)
                if not sel.any():
                    continue
                d = N.bus_demand_mw(net, prof, [b], [c])[:, 0]
                filas.append({"bus": b, "categoria": c, "p_punta_necesidad_mw": float(d[hp]),
                              "energia_anual_mwh": float(d.sum())})
        pv = pd.DataFrame(filas)
        pv.round(4).to_csv(Z.PROV_Z2[anio], index=False)
        print(f"\nProveedores zona 2, {anio} (hora de máxima carga {hp}):")
        print(pv.pivot_table(index="bus", columns="categoria", values="p_punta_necesidad_mw", aggfunc="sum")
              .fillna(0).round(3).to_string())

    # ---- 4) reserva
    r1 = pd.read_csv(Z.OUT / "reserva_van.csv").set_index("anio")
    filas = []
    for t in r1.index:
        act = [n for n in Z.LINEAS if t >= activ[n]]
        I = sum(Z.REFUERZO[n][0] for n in act)
        om = sum(Z.REFUERZO[n][1] for n in act)
        va = I * R_TASA / (1 + R_TASA)
        dp = float(r1.at[t, "dperdidas_keur"]) * I / Z.I_ZONA1
        filas.append({"anio": t, "lineas": "+".join(act) or "-", "I_lineas_keur": I, "valor_aplazar_keur": va,
                      "om_keur": om, "dperdidas_keur": dp, "reserva_keur": max(0.0, va + om - dp)})
    rz = pd.DataFrame(filas)
    rz.round(3).to_csv(Z.RESERVA_Z2, index=False)
    print("\nReserva zona 2 (k€/año):")
    print(rz[(rz.anio >= 2029) & (rz.anio <= 2037)].round(2).to_string(index=False))

    Z.PARAM_Z2.write_text(json.dumps({"s_pct_mw": s, "K": K, "zona": zona, "congestion": cong}, indent=1))
    print(f"\nEscrito {Z.PARAM_Z2}, {Z.PROV_Z2[2030].name}, {Z.PROV_Z2[2050].name} y {Z.RESERVA_Z2.name}")


if __name__ == "__main__":
    main()
