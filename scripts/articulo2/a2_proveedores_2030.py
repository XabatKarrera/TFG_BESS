"""Artículo 2 · proveedores potenciales de reducción de demanda aguas abajo de las líneas 1-2 / 2-3 (2030).

Para cada nudo aguas abajo y cada categoría de carga (residencial, comercial_industrial, ve_hogar_libre,
ve_hogar_valle, ve_trabajo…) da la demanda en las horas de congestión H y en la ventana W del producto
de disponibilidad. Usa las funciones del paquete (load_scenario, build_network, build_profiles,
bus_demand_mw), así que la red y los perfiles son los mismos que ve el MILP del Artículo 1.

H y W salen de results/articulo2/necesidad_red_2030.csv (a2_curva_oferta_bateria.py).
Ligero: no hay flujo de cargas ni optimización. Uso desde la raíz del repo:
    nice -n 19 python scripts/articulo2/a2_proveedores_2030.py
"""
from __future__ import annotations

import argparse
import inspect
import sys
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import pandapower.topology as top

import bess_research.network as N
from bess_research.config import load_scenario

# ---------------------------------------------------------------- parámetros
ESCENARIO = Path("config/scenarios/2030/sin_actuar_2030_anual.yaml")
LINEA_AGUAS_ARRIBA = (2, 3)            # se corta 2-3: lo que queda colgando de 3 está aguas abajo de 1-2 y 2-3
NECESIDAD = Path("results/articulo2/necesidad_red_2030.csv")
SALIDA = Path("results/articulo2/proveedores_2030.csv")
HORA_PUNTA = 356                       # 15-01-2025 20:00, máxima necesidad


def asegurar_ve_y_crecimiento(net, cfg, prof) -> list[str]:
    """build_network puede devolver la red sin crecimiento ni VE: se añaden si faltan."""
    notas = []
    cats = net.load.categoria.astype(str).str.strip()
    if not cats.str.startswith("ve_").any() and cfg.get("ev"):
        try:
            if cfg.get("demand_growth"):
                N.apply_demand_growth(net, cfg["demand_growth"])
                notas.append("aplicado apply_demand_growth")
            N.add_ev_loads(net, cfg["ev"], prof, 1.0)
            notas.append("añadido add_ev_loads")
        except TypeError as e:
            sys.exit(f"No sé llamar a las funciones del paquete ({e}).\n"
                     f"apply_demand_growth{inspect.signature(N.apply_demand_growth)}\n"
                     f"add_ev_loads{inspect.signature(N.add_ev_loads)}")
    else:
        notas.append("build_network ya trae el VE")
    return notas


def nudos_aguas_abajo(net) -> list[int]:
    g = top.create_nxgraph(net, respect_switches=True)
    a, b = LINEA_AGUAS_ARRIBA
    if not g.has_edge(a, b):
        sys.exit(f"No hay rama {a}-{b} en la red del escenario")
    g.remove_edge(a, b)
    return sorted(int(x) for x in nx.node_connected_component(g, b))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limite", type=float, default=80.0, help="límite de carga con el que se calculó la necesidad")
    ap.add_argument("--escenario", default=str(ESCENARIO), help="otro escenario (p. ej. el de 2050): H no aplica")
    args = ap.parse_args()
    ruta = NECESIDAD if args.limite == 80.0 else NECESIDAD.with_name(f"{NECESIDAD.stem}_lim{args.limite:g}.csv")
    sal = SALIDA if args.limite == 80.0 else SALIDA.with_name(f"{SALIDA.stem}_lim{args.limite:g}.csv")
    esc = Path(args.escenario)
    otro = esc != ESCENARIO
    if otro:
        sal = SALIDA.with_name(f"proveedores_{esc.stem}.csv")
    cfg = load_scenario(esc)
    net = N.build_network(cfg)
    prof = N.build_profiles(cfg)
    notas = asegurar_ve_y_crecimiento(net, cfg, prof)
    if len(prof) != 8760:
        sys.exit(f"Perfiles con {len(prof)} horas; se esperaban 8760")
    nd = pd.read_csv(ruta)
    H = nd.need_mw.to_numpy() > 0
    W = nd.ventana.astype(bool).to_numpy()
    if otro:   # la ventana es de calendario (vale); las horas de congestión de 2030 no: se usa la hora de punta de W
        H = np.zeros_like(W)
    abajo = nudos_aguas_abajo(net)
    cats = sorted(net.load.categoria.astype(str).str.strip().unique())

    filas = []
    for b in abajo:
        for c in cats:
            sel = (net.load.bus == b) & (net.load.categoria.astype(str).str.strip() == c)
            if not sel.any():
                continue
            d = N.bus_demand_mw(net, prof, [b], [c])[:, 0]
            filas.append({"bus": b, "categoria": c, "nombres": ";".join(net.load.loc[sel, "name"].astype(str)),
                          "p_ref_mw": float(net.load.loc[sel, "p_mw"].sum()) if "p_mw" in net.load else np.nan,
                          "p_punta_necesidad_mw": float(d[HORA_PUNTA]),
                          "p_media_H_mw": float(d[H].mean()) if H.any() else np.nan,
                          "p_min_H_mw": float(d[H].min()) if H.any() else np.nan,
                          "p_media_W_mw": float(d[W].mean()), "p_max_W_mw": float(d[W].max()),
                          "energia_W_mwh": float(d[W].sum()), "energia_anual_mwh": float(d.sum())})
    out = pd.DataFrame(filas)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    out.round(4).to_csv(sal, index=False)

    # ------------------------------------------------------------ diagnóstico
    pd.set_option("display.width", 200)
    print(f"Escenario {esc.name} · {', '.join(notas)} · nudos aguas abajo: {abajo}")
    print(f"Categorías en la red: {cats}")
    if args.limite == 80.0 and nd.need_mw.max() > 0.2:
        print("AVISO: la necesidad máx. supera 0,2 MW; ¿se calculó con --limite 77.4? Relanza a2_curva_oferta_bateria.py sin --limite.")
    print(f"Horas de congestión H = {int(H.sum())} · ventana W = {int(W.sum())} h")
    piv = out.pivot_table(index="bus", columns="categoria", values="p_punta_necesidad_mw", aggfunc="sum").round(3)
    print("\nDemanda por nudo y categoría a las 20 h del 15-01 (MW):")
    print(piv.fillna(0).to_string())
    tot = out.groupby("categoria")[["p_punta_necesidad_mw", "p_media_H_mw", "p_media_W_mw", "energia_W_mwh"]].sum()
    print("\nTotal aguas abajo por categoría:")
    print(tot.round(3).to_string())
    print(f"\nNecesidad máx. = {nd.need_mw.max():.3f} MW · escrito {sal} (necesidad de {ruta.name})")


if __name__ == "__main__":
    main()
