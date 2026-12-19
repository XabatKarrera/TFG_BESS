"""Artículo 2 · curva de oferta de la batería de un tercero en la subasta de disponibilidad de 2030.

Para cada nivel de compromiso x (fracción de la necesidad de la red) se dimensiona la batería
(P, E variables) que minimiza el coste neto del tercero haciendo arbitraje y cumpliendo:

    p_descarga_t − p_carga_t ≥ x · need_t      en las horas de congestión H

    need_t = (L_t − 80 %) / s   [MW],   L_t = carga máxima de líneas sin batería (AC, Art. 1)
    s      = sensibilidad %/MW de la carga a la inyección neta en el nudo 10, ajustada con el
             despacho de B (con_bess frente a sin_bess)

    oferta(x) = C_fijo + C_var(P*, E*) − (ingreso_arb − degradación)
              = dinero que falta (frente al arbitraje libre con P*, E*) + coste de oportunidad

Mismas hipótesis que a2_arbitraje_libre.py (de donde se importan): previsión perfecta, precio
OMIE 2025, sin binarias horarias, SOC inicial = final, E/P entre los límites de defaults.yaml.
La captura < 100 % se aplica después, sobre el ingreso (como en B15). Comprobación: con x = 1 y
r = 6,58 % la oferta debe estar cerca del coste del tercero de B8 (21,36 k€/año) y P* de 0,236 MW.

Ligero: 13 niveles × 3 tasas = 39 LP + 39 LP libres, HiGHS, un hilo. Uso desde la raíz del repo:
    nice -n 19 python scripts/articulo2/a2_curva_oferta_bateria.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.optimize import linprog

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_arbitraje_libre as A  # noqa: E402

# ---------------------------------------------------------------- parámetros
AC = A.DIR_B / "ac_comparison.parquet"
LIMITE_PCT = 80.0                    # criterio AC (caso central); --limite 77.4 reproduce B del Art. 1
# Producto de disponibilidad (decisión 16-11): ventana fija conocida de antemano. Dentro de ella,
# al empezar cada hora la batería guarda energía para entregar R = x·need_max durante DURACION_H.
VENTANA_MESES = (12, 1, 2)
VENTANA_HORAS = (19, 20, 21)          # horas que empiezan a las 19, 20 y 21 h (19–22 h, hora local)
VENTANA_LABORABLES = True
DURACION_H = 2.0                      # mayor racha de congestión observada (20–21 h)
MODOS = ("horas_exactas", "ventana")  # sin ventana (previsión perfecta) / con ventana
NIVELES_X = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.25, 1.5, 2.0)  # >1: necesidad mayor
TASAS = A.TASAS
CAPTURAS = (1.0, 0.85, 0.70)
SALIDA = Path("results/articulo2/curva_oferta_bateria.csv")
SALIDA_NEED = Path("results/articulo2/necesidad_red_2030.csv")


def ruta_necesidad(limite: float) -> Path:
    """El caso central (80 %) en necesidad_red_2030.csv; las sensibilidades, con sufijo (no lo pisan)."""
    return SALIDA_NEED if limite == LIMITE_PCT else SALIDA_NEED.with_name(f"{SALIDA_NEED.stem}_lim{limite:g}.csv")


def ventana(idx: pd.DatetimeIndex) -> np.ndarray:
    w = idx.month.isin(VENTANA_MESES) & idx.hour.isin(VENTANA_HORAS)
    if VENTANA_LABORABLES:
        w &= idx.dayofweek < 5
    return np.asarray(w)


def necesidad(bus: int, limite: float) -> tuple[np.ndarray, float, float, dict, np.ndarray]:
    ac = pd.read_parquet(AC)
    W = ventana(pd.DatetimeIndex(ac.index))
    L = ac[("sin_bess", "max_line_loading_pct")].to_numpy(float)
    Lc = ac[("con_bess", "max_line_loading_pct")].to_numpy(float)
    op = pd.read_parquet(A.OPER)
    op = op[op.bus == bus].sort_values("time")
    inj = (op.p_discharge_mw - op.p_charge_mw).to_numpy(float)
    if not (len(L) == len(inj) == 8760):
        sys.exit(f"Horas: AC {len(L)}, operación {len(inj)}; se esperaban 8760")
    m = np.abs(inj) > 1e-3
    s = float((inj[m] * (L[m] - Lc[m])).sum() / (inj[m] ** 2).sum())   # %/MW, por el origen
    res = (L[m] - Lc[m]) - s * inj[m]
    r2 = 1 - float((res ** 2).sum() / ((L[m] - Lc[m]) ** 2).sum())
    need = np.where(L > limite, (L - limite) / s, 0.0)
    H = need > 0
    diag = {"horas_congestion": int(H.sum()), "need_max_mw": float(need.max()),
            "horas_ventana": int(W.sum()), "congestion_fuera_ventana": int((H & ~W).sum()),
            "need_mwh": float(need.sum() * A.DT_H), "L_max_pct": float(L.max()),
            "cobertura_B_min": float(np.min(inj[H] / need[H])) if H.any() else np.nan,
            "Lcon_max_pct": float(Lc.max())}
    pd.DataFrame({"hora": np.arange(len(L)), "carga_sin_bess_pct": L, "carga_con_bess_pct": Lc,
                  "inyeccion_B_mw": inj, "need_mw": need, "ventana": W}).to_csv(ruta_necesidad(limite), index=False)
    return need, s, r2, diag, W


def lp_dimensionado(price, need, x, bat, cos, r, ipc, W=None, R=0.0):
    """min  Σ price·(pc − pd) + deg·pd + aE·E + aP·P   s.a. dinámica, límites y obligación.

    Con ventana W: P ≥ R y, al empezar cada hora t de W, soc_{t−1} ≥ smin·E + R·DURACION_H/ηd.
    """
    T = len(price)
    ec, ed = float(bat["efficiency_charge"]), float(bat["efficiency_discharge"])
    smin, smax, s0 = float(bat["soc_min"]), float(bat["soc_max"]), float(bat["soc_initial"])
    k_ep_min, k_ep_max = float(bat["e_to_p_min_h"]), float(bat["e_to_p_max_h"])
    vida, om = int(cos["lifetime_years"]), float(cos["om_pct_capex_year"])
    f = A.frc(r, vida) + om
    aE, aP = f * float(cos["capex_energy_eur_per_mwh"]), f * float(cos["capex_power_eur_per_mw"])
    deg, dt = float(cos["degradation_eur_per_mwh"]), A.DT_H
    nv = 3 * T + 2                       # [pc, pd, soc, P, E]
    iP, iE = 3 * T, 3 * T + 1
    c = np.concatenate([price * dt, (-price + deg) * dt, np.zeros(T), [aP, aE]])
    I = sparse.identity(T, format="csr")
    Z = sparse.csr_matrix((T, T))
    sh = sparse.diags([-np.ones(T - 1)], [-1], shape=(T, T), format="csr")
    colE = sparse.csr_matrix((-s0 * np.r_[1.0, np.zeros(T - 1)], (np.arange(T), np.full(T, 0))), shape=(T, 1))
    # dinámica: soc_t − soc_{t−1} − ec·dt·pc + dt/ed·pd = 0 ; soc_{−1} = s0·E
    Aeq = sparse.hstack([-ec * dt * I, (dt / ed) * I, I + sh, sparse.csr_matrix((T, 1)), colE], format="csr")
    fin = sparse.csr_matrix(([1.0, -s0], ([0, 0], [2 * T + T - 1, iE])), shape=(1, nv))
    Aeq = sparse.vstack([Aeq, fin], format="csr")
    beq = np.zeros(T + 1)
    colP = sparse.csr_matrix(-np.ones((T, 1)))
    colEm = lambda k: sparse.csr_matrix(k * np.ones((T, 1)))  # noqa: E731
    z1 = sparse.csr_matrix((T, 1))
    rows = [sparse.hstack([I, Z, Z, colP, z1]),               # pc ≤ P
            sparse.hstack([Z, I, Z, colP, z1]),               # pd ≤ P
            sparse.hstack([Z, Z, I, z1, colEm(-smax)]),       # soc ≤ smax·E
            sparse.hstack([Z, Z, -I, z1, colEm(smin)])]       # soc ≥ smin·E
    b = [np.zeros(T)] * 4
    ep = sparse.csr_matrix(([k_ep_min, -1.0, -k_ep_max, 1.0], ([0, 0, 1, 1], [iP, iE, iP, iE])), shape=(2, nv))
    rows.append(ep)                                           # E ≥ kmin·P ; E ≤ kmax·P
    b.append(np.zeros(2))
    H = np.flatnonzero(need > 0)
    if len(H) and x > 0:
        ob = sparse.csr_matrix((np.r_[np.ones(len(H)), -np.ones(len(H))],
                                (np.r_[np.arange(len(H)), np.arange(len(H))], np.r_[H, T + H])),
                               shape=(len(H), nv))            # pc − pd ≤ −x·need
        rows.append(ob)
        b.append(-x * need[H])
    if W is not None and R > 0:
        tw = np.flatnonzero(W)
        tw = tw[tw >= 1]
        k = len(tw)
        res_rows = sparse.csr_matrix((np.r_[-np.ones(k), smin * np.ones(k)],
                                      (np.r_[np.arange(k), np.arange(k)], np.r_[2 * T + tw - 1, np.full(k, iE)])),
                                     shape=(k, nv))           # −soc_{t−1} + smin·E ≤ −R·d/ηd
        rows.append(res_rows)
        b.append(np.full(k, -R * DURACION_H / ed))
        rows.append(sparse.csr_matrix(([-1.0], ([0], [iP])), shape=(1, nv)))   # −P ≤ −R
        b.append(np.array([-R]))
    Aub = sparse.vstack(rows, format="csr")
    bub = np.concatenate(b)
    bounds = [(0, None)] * (3 * T) + [(0, float(bat["p_max_mw"])), (0, float(bat["e_max_mwh"]))]
    res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method="highs")
    if res.status != 0:
        return None
    v = res.x
    pc, pd_ = v[:T], v[T:2 * T]
    return {"P": v[iP], "E": v[iE], "ingreso": float((price * (pd_ - pc)).sum() * dt) / 1e3,
            "degr": deg * float(pd_.sum() * dt) / 1e3,
            "C_var": (aP * v[iP] + aE * v[iE]) / 1e3,
            "C_fijo": f * float(cos["capex_fixed_eur_per_site"]) * ipc / 1e3}


def main() -> None:
    bat, cos, ipc = A.leer_config()
    price = pd.read_csv(A.PRECIO)["price_eur_mwh"].to_numpy(float)
    d = pd.read_csv(A.DESIGN)
    bus = int(d.loc[d.installed == 1, "bus"].iloc[0])
    ap = argparse.ArgumentParser()
    ap.add_argument("--limite", type=float, default=LIMITE_PCT, help="límite de carga AC (%%); 77.4 ≈ B del Art. 1")
    args = ap.parse_args()
    need, s, r2, diag, W = necesidad(bus, args.limite)
    print(f"Límite {args.limite:.1f} % · sensibilidad {s:.2f} %/MW (R² = {r2:.3f}) · "
          f"{diag['horas_congestion']} h de congestión ({diag['congestion_fuera_ventana']} fuera de la ventana) · "
          f"necesidad máx. {diag['need_max_mw']:.3f} MW, {diag['need_mwh']:.2f} MWh/año · "
          f"ventana {diag['horas_ventana']} h · cobertura mínima de B = {diag['cobertura_B_min']:.2f}")
    if diag["congestion_fuera_ventana"]:
        print("AVISO: hay congestión fuera de la ventana; la obligación de entrega la cubre igualmente.")
    deg = float(cos["degradation_eur_per_mwh"])
    filas = []
    for modo in MODOS:
      for r in TASAS:
        for x in NIVELES_X:
            R = x * diag["need_max_mw"]
            Wm = W if modo == "ventana" else None
            o = lp_dimensionado(price, need, x, bat, cos, r, ipc, Wm, R)
            if o is None:
                filas.append({"modo": modo, "limite_pct": args.limite, "tasa_tercero": r, "x": x,
                              "factible": False})
                continue
            libre = A.lp_arbitraje(price, o["P"], o["E"], bat, deg)
            ing_l = float((libre.precio_eur_mwh * (libre.p_descarga_mw - libre.p_carga_mw)).sum()) / 1e3
            net_l = ing_l - deg * float(libre.p_descarga_mw.sum()) / 1e3
            C = o["C_fijo"] + o["C_var"]
            fila = {"modo": modo, "limite_pct": args.limite, "tasa_tercero": r, "x": x, "factible": True,
                    "compromiso_mw": x * diag["need_max_mw"], "compromiso_mwh": x * diag["need_mwh"],
                    "P_mw": o["P"], "E_mwh": o["E"], "C_fijo_keur": o["C_fijo"], "C_var_keur": o["C_var"],
                    "ingreso_arb_keur": o["ingreso"], "degradacion_keur": o["degr"],
                    "dinero_que_falta_keur": C - net_l,
                    "coste_oportunidad_keur": net_l - (o["ingreso"] - o["degr"])}
            for cap in CAPTURAS:
                fila[f"oferta_cap{int(cap * 100)}_keur"] = C - (cap * o["ingreso"] - o["degr"])
            fila["oferta_eur_mw_anio"] = fila["oferta_cap100_keur"] * 1e3 / fila["compromiso_mw"]
            filas.append(fila)
    out = pd.DataFrame(filas)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    sal = SALIDA if args.limite == LIMITE_PCT else SALIDA.with_name(f"{SALIDA.stem}_lim{args.limite:g}.csv")
    out.round(4).to_csv(sal, index=False)

    # ------------------------------------------------------------ diagnóstico
    pd.set_option("display.width", 220)
    cols = ["modo", "x", "compromiso_mw", "P_mw", "E_mwh", "dinero_que_falta_keur",
            "coste_oportunidad_keur", "oferta_cap100_keur", "oferta_cap85_keur", "oferta_eur_mw_anio"]
    sel = out[(out.tasa_tercero == 0.08) & out.x.isin([0.2, 0.5, 1.0, 2.0])]
    print("\nTasa del tercero 8 %:")
    print(sel[cols].round(3).to_string(index=False))
    ref = out[(out.modo == "horas_exactas") & (out.tasa_tercero == 0.0658) & (out.x == 1.0)]
    if len(ref) and ref.factible.iloc[0]:
        rr = ref.iloc[0]
        print(f"\nReproducción (x = 1, r = 6,58 %): oferta {rr.oferta_cap100_keur:.2f} k€/año "
              f"(B8: 21,36), P* = {rr.P_mw:.3f} MW (B: 0,236), E* = {rr.E_mwh:.3f} MWh (B: 0,484)")
    print(f"Escrito {sal} y {ruta_necesidad(args.limite)}")


if __name__ == "__main__":
    main()
