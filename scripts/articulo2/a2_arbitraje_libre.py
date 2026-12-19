"""Artículo 2 · caso A: arbitraje libre de la batería del tercero (sin red), 2030.

Oferta mínima del tercero en la subasta de disponibilidad de 2030:

    oferta = C_bat − netB = (C_bat − netA) + (netA − netB)
             ─────────────   ───────────    ────────────
             coste neto B    dinero que     coste de oportunidad
             (Artículo 1)    falta          de cumplir con la red

    C_bat = inversión anualizada (tasa r, 15 años) + O&M (2,5 % del capex)
    netX  = ingreso por arbitraje − degradación, en el caso X

Caso B: MILP del Artículo 1 (baterias_hibrido_arbitraje_2030_anual), co-optimizado con la red.
        Se lee de results/comparacion_anual/costes.csv (arbitraje = Δ energía − Δ pérdidas).
Caso A: este script. LP de una sola batería, mismo tamaño y parámetros (config/defaults.yaml),
        precio OMIE 2025, previsión perfecta, sin red. Mismas hipótesis que optimization.py:
        sin binarias horarias, SOC inicial = final, degradación en €/MWh descargado [comprobar].

Comprobación: con r = 6,58 %, C_bat − netB tiene que dar el coste del tercero de B8 (21,36 k€/año).
A es una relajación de B: netA ≥ netB. Si no se cumple, las definiciones no casan y se avisa.

Ligero (segundos, HiGHS, sin Gurobi). Uso desde la raíz del repo:
    nice -n 19 python scripts/articulo2/a2_arbitraje_libre.py
    nice -n 19 python scripts/articulo2/a2_arbitraje_libre.py --e-mwh 0.47   # si no encuentra E
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy import sparse
from scipy.optimize import linprog

# ---------------------------------------------------------------- parámetros
DEFAULTS = Path("config/defaults.yaml")
PRECIO = Path("data/omie/precio_es_2025_perfil.csv")
COSTES = Path("results/comparacion_anual/costes.csv")
B8 = Path("results/revision/B8/precio_techo.csv")
B15 = Path("results/revision/B15/precio_techo_unidades.csv")
ESC_B = ("2030_anual", "baterias_hibrido_arbitraje")
DIR_B = Path("results/2030/baterias_hibrido_arbitraje_2030_anual")
DESIGN = DIR_B / "design.csv"                 # tamaño exacto (installed == 1)
OPER = DIR_B / "bess_operation.parquet"      # despacho horario de B
TASAS = (0.0658, 0.08, 0.10)          # reproducción Art. 1 / caso central / cota alta
SALIDA = Path("results/articulo2/arbitraje_libre.csv")
SALIDA_H = Path("results/articulo2/arbitraje_libre_horario.csv")
DT_H = 1.0
TOL_KEUR = 0.15                       # tolerancia de la comprobación frente a B8 (k€/año)
TOL_REL_B = 0.01                      # tolerancia relativa de netA ≥ netB (contabilidad AC de B)


def frc(r: float, n: int) -> float:
    return r * (1 + r) ** n / ((1 + r) ** n - 1)


def leer_config() -> tuple[dict, dict, float]:
    cfg = yaml.safe_load(DEFAULTS.read_text())
    ipc = float(cfg.get("reinforcement", {}).get("price_index", 1.0))
    if ipc == 1.0:
        print("AVISO: reinforcement.price_index = 1.0 en defaults.yaml; el coste fijo queda en € de 2015")
    return cfg["battery"], cfg["costs"], ipc


def fila_b() -> pd.Series:
    cst = pd.read_csv(COSTES)
    m = (cst["anio"].astype(str) == ESC_B[0]) & cst.astype(str).eq(ESC_B[1]).any(axis=1)
    if m.sum() != 1:
        sys.exit(f"No encuentro una sola fila {ESC_B} en {COSTES} ({m.sum()} filas). Columnas: {list(cst.columns)}")
    return cst[m].iloc[0]


def tamano(fila: pd.Series, args) -> tuple[float, float, int | None]:
    if args.p_mw is None and args.e_mwh is None and DESIGN.exists():
        d = pd.read_csv(DESIGN)
        d = d[d.installed == 1]
        if len(d) != 1:
            sys.exit(f"{DESIGN}: se esperaba un emplazamiento instalado, hay {len(d)}")
        r = d.iloc[0]
        print(f"batería de B ({DESIGN}): nudo {int(r.bus)}, P = {r.p_n_mw:.4f} MW, E = {r.e_n_mwh:.4f} MWh")
        return float(r.p_n_mw), float(r.e_n_mwh), int(r.bus)
    p = args.p_mw
    if p is None:
        b15 = pd.read_csv(B15)
        p = float(b15.loc[b15["anio"] == 2030, "P_mw"].iloc[0])
    e = args.e_mwh
    det = str(fila.get("detalle", ""))
    if e is None:
        hit = re.search(r"(\d+(?:[.,]\d+)?)\s*MWh", det)
        if not hit:
            sys.exit(f"No encuentro la energía de la batería en 'detalle': «{det}». Pásala con --e-mwh.")
        e = float(hit.group(1).replace(",", "."))
    print(f"detalle de B: «{det}»\n→ batería usada: P = {p:.3f} MW, E = {e:.3f} MWh (compruébalo)")
    return p, e, None


def despacho_b(bus: int, price: np.ndarray, deg: float) -> dict | None:
    """Despacho horario de B valorado con el mismo criterio que A (precio × energía en bornes)."""
    if bus is None or not OPER.exists():
        return None
    d = pd.read_parquet(OPER)
    d = d[d.bus == bus].sort_values("time")
    if len(d) != len(price):
        sys.exit(f"{OPER}: {len(d)} horas para el nudo {bus}, se esperaban {len(price)}")
    pc, pd_ = d.p_charge_mw.to_numpy(float), d.p_discharge_mw.to_numpy(float)
    ing = float((price * (pd_ - pc)).sum() * DT_H) / 1e3
    e_dis = float(pd_.sum() * DT_H)
    return {"pc": pc, "pd": pd_, "ingreso_keur": ing, "degr_keur": deg * e_dis / 1e3, "e_dis_mwh": e_dis}


def lp_arbitraje(price: np.ndarray, p: float, e: float, bat: dict, deg: float) -> pd.DataFrame:
    T = len(price)
    ec, ed = float(bat["efficiency_charge"]), float(bat["efficiency_discharge"])
    smin, smax, s0 = float(bat["soc_min"]), float(bat["soc_max"]), float(bat["soc_initial"])
    e0 = s0 * e
    # variables: [pc_0..pc_T-1, pd_0..pd_T-1, soc_0..soc_T-1] (soc al final de cada hora, MWh)
    c = np.concatenate([price * DT_H, (-price + deg) * DT_H, np.zeros(T)])
    eye = sparse.identity(T, format="csr")
    shift = sparse.diags([-np.ones(T - 1)], [-1], shape=(T, T), format="csr")
    A = sparse.hstack([-ec * DT_H * eye, (DT_H / ed) * eye, eye + shift], format="csr")
    b = np.zeros(T)
    b[0] = e0
    bounds = [(0, p)] * (2 * T) + [(smin * e, smax * e)] * (T - 1) + [(e0, e0)]
    res = linprog(c, A_eq=A, b_eq=b, bounds=bounds, method="highs")
    if res.status != 0:
        sys.exit(f"LP no resuelto: {res.message}")
    x = res.x
    return pd.DataFrame({"hora": np.arange(T), "precio_eur_mwh": price,
                         "p_carga_mw": x[:T], "p_descarga_mw": x[T:2 * T], "soc_mwh": x[2 * T:]})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--p-mw", type=float, default=None)
    ap.add_argument("--e-mwh", type=float, default=None)
    args = ap.parse_args()

    bat, cos, ipc = leer_config()
    price = pd.read_csv(PRECIO)["price_eur_mwh"].to_numpy(float)
    if len(price) != 8760:
        sys.exit(f"{PRECIO}: {len(price)} horas, se esperaban 8760")
    fb = fila_b()
    p, e, bus = tamano(fb, args)
    deg = float(cos["degradation_eur_per_mwh"])
    dB = despacho_b(bus, price, deg)

    h = lp_arbitraje(price, p, e, bat, deg)
    e_dis = float(h.p_descarga_mw.sum() * DT_H)
    ing_a = float((h.precio_eur_mwh * (h.p_descarga_mw - h.p_carga_mw)).sum() * DT_H) / 1e3
    deg_a = deg * e_dis / 1e3
    simult = (h.p_carga_mw > 1e-6) & (h.p_descarga_mw > 1e-6)
    ciclos = e_dis / (e * (float(bat["soc_max"]) - float(bat["soc_min"])))

    ing_b = -float(fb["arbitraje_eur_anio"]) / 1e3          # en costes.csv la ganancia es negativa
    deg_b = float(fb["degradacion_eur_anio"]) / 1e3
    net_a, net_b = ing_a - deg_a, ing_b - deg_b
    # Coste de oportunidad con el MISMO criterio en A y B: el despacho horario de B valorado como A.
    if dB is not None:
        net_b_dir = dB["ingreso_keur"] - dB["degr_keur"]
        coste_op = net_a - net_b_dir
        dif = (np.abs(h.p_descarga_mw.to_numpy() - dB["pd"]) + np.abs(h.p_carga_mw.to_numpy() - dB["pc"]))
        horas_dif = int((dif > 1e-3).sum())
        e_movida = float(0.5 * dif.sum() * DT_H)
    else:
        net_b_dir, coste_op, horas_dif, e_movida = np.nan, net_a - net_b, -1, np.nan

    capex = (e * float(cos["capex_energy_eur_per_mwh"]) + p * float(cos["capex_power_eur_per_mw"])
             + float(cos["capex_fixed_eur_per_site"]) * ipc)
    om = float(cos["om_pct_capex_year"]) * capex / 1e3
    vida = int(cos["lifetime_years"])

    b8 = pd.read_csv(B8)
    filas = []
    for r in TASAS:
        c_bat = capex * frc(r, vida) / 1e3 + om
        ref = b8.loc[(b8.anio == 2030) & np.isclose(b8.tasa_tercero.astype(float), r), "coste_tercero_keur"]
        filas.append({
            "tasa_tercero": r, "P_mw": p, "E_mwh": e, "capex_keur": capex / 1e3,
            "C_bat_keur": c_bat, "ingreso_arb_A_keur": ing_a, "degradacion_A_keur": deg_a,
            "ingreso_arb_B_keur": ing_b, "degradacion_B_keur": deg_b,
            "neto_B_directo_keur": net_b_dir,
            "dinero_que_falta_keur": c_bat - net_a, "coste_oportunidad_keur": coste_op,
            "oferta_min_keur": c_bat - net_b,
            "horas_despacho_distinto": horas_dif, "energia_redespachada_mwh": e_movida,
            "coste_tercero_B8_keur": float(ref.iloc[0]) if len(ref) else np.nan,
            "E_descargada_A_mwh": e_dis, "ciclos_equiv_A": ciclos,
            "horas_carga_y_descarga_A": int(simult.sum()),
            "horas_simult_precio_neg_A": int((simult & (h.precio_eur_mwh < 0)).sum()),
        })
    out = pd.DataFrame(filas)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    out.round(3).to_csv(SALIDA, index=False)
    h.to_csv(SALIDA_H, index=False)

    # ------------------------------------------------------------ diagnóstico
    pd.set_option("display.width", 200)
    print(out[["tasa_tercero", "C_bat_keur", "dinero_que_falta_keur", "coste_oportunidad_keur",
               "oferta_min_keur", "coste_tercero_B8_keur"]].round(4).to_string(index=False))
    print(f"\nA (libre):  ingreso {ing_a:.2f} − degradación {deg_a:.2f} = {net_a:.2f} k€/año; "
          f"{e_dis:.1f} MWh descargados, {ciclos:.0f} ciclos equivalentes")
    print(f"B (red):    ingreso {ing_b:.2f} − degradación {deg_b:.2f} = {net_b:.2f} k€/año")
    err_dir = False
    if dB is not None:
        print(f"B (despacho horario valorado como A): ingreso {dB['ingreso_keur']:.3f} − degradación "
              f"{dB['degr_keur']:.3f} = {net_b_dir:.3f} k€/año; {dB['e_dis_mwh']:.1f} MWh descargados")
        print(f"Coste de oportunidad (mismo criterio): {coste_op:+.3f} k€/año · {horas_dif} h con despacho "
              f"distinto · {e_movida:.1f} MWh redespachados")
        if coste_op < -1e-3:
            err_dir = True
            print("ERROR: B mejor que A con el mismo criterio: A no es el óptimo (revisa SOC, rendimientos o precio).")
    print(f"Horas con carga y descarga a la vez en A: {int(simult.sum())} "
          f"({int((simult & (h.precio_eur_mwh < 0)).sum())} con precio negativo)")
    ok = not err_dir
    # B se mide en la subestación con el flujo AC (Δ energía − Δ pérdidas, mip_gap 0,5 %) y el
    # tamaño de 'detalle' está redondeado: diferencias del orden de TOL_REL_B no son significativas.
    tol_b = max(TOL_KEUR, TOL_REL_B * abs(net_b))
    if dB is not None:
        print(f"(Contabilidad AC de costes.csv: netA − netB = {net_a - net_b:+.3f} k€/año; solo informativo.)")
    elif net_a < net_b - tol_b:
        ok = False
        print("ERROR: netA < netB. A debería ser una relajación de B: revisa tamaño, degradación o SOC.")
    elif net_a < net_b:
        print(f"Nota: netA − netB = {net_a - net_b:+.3f} k€/año, dentro de la tolerancia ({tol_b:.2f}): "
              "coste de oportunidad ≈ 0.")
    r0 = out.iloc[0]
    if np.isfinite(r0.coste_tercero_B8_keur) and abs(r0.oferta_min_keur - r0.coste_tercero_B8_keur) > TOL_KEUR:
        ok = False
        print(f"AVISO: con r = 6,58 % la oferta ({r0.oferta_min_keur:.2f}) no reproduce B8 "
              f"({r0.coste_tercero_B8_keur:.2f}). Revisa cómo calcula C_bat bateria_k() en precio_corte.py.")
    print(f"\n{'OK' if ok else 'REVISAR'} · escrito {SALIDA} y {SALIDA_H}")


if __name__ == "__main__":
    main()
