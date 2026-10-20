"""Comparación: valoración económica (coste anual equivalente) y tabla técnica."""
from __future__ import annotations
from ..config import results_dir

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.transforms import offset_copy

from .. import plotting  # noqa: F401  (estilo común de las figuras)
from ..config import PROJECT_ROOT, load_scenario
from ..costes import annualized_cost
from ..diagnostico import diagnose
from ..network import build_profiles
from ..plotting import INK, INK2
from .datos import BATTERIES, HYBRIDS, LABEL, year_factor
from . import datos as _datos


# --------------------------------------------------------------------------- costes
def battery_capex(design: pd.DataFrame, costs: dict) -> float:
    """Inversión de las baterías instaladas (€): energía + potencia + coste fijo por emplazamiento."""
    return float((design.e_n_mwh * costs["capex_energy_eur_per_mwh"]
                  + design.p_n_mw * costs["capex_power_eur_per_mw"]
                  + costs["capex_fixed_eur_per_site"]).sum())


def precio_pago_flex(cfg) -> float:
    """Precio pagado por MWh de flexibilidad: payment_price_eur_mwh si se indica; si no,
    el de la optimización (price_eur_mwh). Permite optimizar con una señal (p. ej. VoLL)
    y valorar con el precio del mercado de flexibilidad."""
    cfg = cfg or {}
    pago = cfg.get("payment_price_eur_mwh")
    return float(cfg.get("price_eur_mwh", 0.0) if pago is None else pago)


def energy_cost_day(horas: pd.DataFrame, price: np.ndarray, dt: float) -> float:
    """Coste de la energía comprada a la red de AT en el día (€)."""
    return float((np.asarray(price) * horas.p_subestacion_mw.to_numpy() * dt).sum())


def violation_hours(tables: dict) -> int:
    """Horas-elemento con sobrecarga, subtensión o sobretensión."""
    return int(tables["lineas"].sobrecarga.sum() + tables["trafos"].sobrecarga.sum()
               + tables["nudos"].subtension.sum() + tables["nudos"].sobretension.sum())


def flex_mw_per_hour(op: pd.DataFrame | None, index, col: str = "p_flex_mw") -> np.ndarray:
    """Reducción de demanda por flexibilidad en cada hora (MW, suma de nudos), alineada con ``index``."""
    out = np.zeros(len(index))
    if op is None or col not in op or not len(op):
        return out
    pos = {ts: k for k, ts in enumerate(index)}
    for ts, v in op.groupby("time")[col].sum().items():
        k = pos.get(ts)
        if k is None:
            if abs(v) > 1e-9:
                raise ValueError(f"Flexibilidad en una hora fuera del horizonte simulado: {ts}")
            continue
        out[k] += v
    return out


def cost_table(year: str, runs: dict) -> pd.DataFrame:
    """Coste anual equivalente de "sin actuar", refuerzo y cada variante de baterías (€/año).

    Todo con los costes de ``sin_actuar_<año>`` (los de defaults.yaml): la tasa, las vidas
    útiles y la degradación son las mismas para todas las alternativas.
    """
    sc = runs["sin_actuar"]["sc"]
    costs, reinf = sc["costs"], sc["reinforcement"]
    rate, dt = costs["discount_rate"], sc["time"]["timestep_hours"]
    per_year = year_factor(runs)   # 365 con un día simulado, 1 con el año completo
    keys = [k for k in ("sin_actuar", "refuerzo", *BATTERIES) if k in runs]
    # La energía y las pérdidas se valoran SIEMPRE con el precio de "sin actuar" (el de mercado),
    # también en las baterías optimizadas con precio plano: el precio plano es una señal para la
    # optimización, no el precio al que la red compra la energía.
    price = runs["sin_actuar"]["profiles"].price_eur_mwh.to_numpy()
    # Flexibilidad de demanda (D30): la energía que el cliente deja de consumir NO es ahorro de la
    # red (la habría pagado él): se suma de vuelta a la energía para que no aparezca como arbitraje.
    # Las pérdidas se miden aparte (perdidas_mw) y no se ven afectadas. El pago al proveedor
    # (precio del escenario × MWh reducidos) es un coste de la red: flexibilidad_eur_anio.
    flex_mw = {k: flex_mw_per_hour(runs[k].get("op"), runs[k]["profiles"].index) for k in keys}
    # Pago (D32): corte puro al precio de flexibility y desplazamiento del VE al de ev_shift. Los
    # resultados anteriores a D32 no tienen p_curtail_mw: ahí toda la reducción neta es corte.
    def _col(k, col):
        op = runs[k].get("op")
        return flex_mw_per_hour(op, runs[k]["profiles"].index, col) if op is not None and col in op else None
    curt_mw = {k: (lambda c: flex_mw[k] if c is None else c)(_col(k, "p_curtail_mw")) for k in keys}
    shift_mw = {k: (lambda c: np.zeros(len(flex_mw[k])) if c is None else c)(_col(k, "p_shift_dn_mw")) for k in keys}
    flex_mwh = {k: float(curt_mw[k].sum() * dt * per_year) for k in keys}
    shift_mwh = {k: float(shift_mw[k].sum() * dt * per_year) for k in keys}
    flex_pay = {k: precio_pago_flex(runs[k]["sc"].get("flexibility")) * flex_mwh[k]
                   + float((runs[k]["sc"].get("ev_shift") or {}).get("price_eur_mwh", 0.0)) * shift_mwh[k]
                for k in keys}
    energy = {k: (energy_cost_day(runs[k]["tables"]["horas"], price, dt)
                  + float((price * flex_mw[k] * dt).sum())) * per_year for k in keys}
    losses_eur = {k: float((price * runs[k]["tables"]["horas"].perdidas_mw.to_numpy() * dt).sum()) * per_year
                  for k in keys}

    acts = pd.read_csv(results_dir(f"sin_actuar_{year}", _datos.RESULTS) / "repotenciacion" / "acciones.csv")
    rows = []
    for key in keys:
        t = runs[key]["tables"]
        if key == "refuerzo":
            capex, om, life, degr = float(acts.capex_eur.sum()), float(acts.om_eur_year.sum()), reinf["lifetime_years"], 0.0
            detail = ", ".join(f"{r.nombre}: {r.antes} → {r.despues}" for r in acts.itertuples())
        elif key in HYBRIDS:
            design, op = runs[key]["design"], runs[key]["op"]
            cb = battery_capex(design, costs)
            tr = acts[acts["tipo"].astype(str).str.startswith("trafo")]
            ct = float(tr.capex_eur.sum())
            capex, life = cb + ct, f'{costs["lifetime_years"]}/{reinf["lifetime_years"]}'
            inv_h = (annualized_cost(cb, 0.0, rate, costs["lifetime_years"])
                     + annualized_cost(ct, 0.0, rate, reinf["lifetime_years"]))
            om = cb * costs["om_pct_capex_year"] + float(tr.om_eur_year.sum())
            degr = float(op.p_discharge_mw.sum() * dt * costs["degradation_eur_per_mwh"] * per_year)
            detail = ", ".join([f"{r.nombre}: {r.antes} → {r.despues}" for r in tr.itertuples()]
                               + [f"nudo {int(d.bus)}: {d.p_n_mw:.2f} MW / {d.e_n_mwh:.2f} MWh" for d in design.itertuples()]
                               + ([f"flexibilidad (corte): {flex_mwh[key]:.0f} MWh/año, pico {curt_mw[key].max():.2f} MW"]
                                  if flex_mwh[key] > 1e-6 else [])
                               + ([f"VE desplazado: {shift_mwh[key]:.0f} MWh/año, pico {shift_mw[key].max():.2f} MW"]
                                  if shift_mwh[key] > 1e-6 else []))
        elif key in BATTERIES:
            design, op = runs[key]["design"], runs[key]["op"]
            capex, life = battery_capex(design, costs), costs["lifetime_years"]
            om = capex * costs["om_pct_capex_year"]   # O&M fijo: % del capex al año (NREL ATB)
            degr = float(op.p_discharge_mw.sum() * dt * costs["degradation_eur_per_mwh"] * per_year)
            detail = ", ".join(f"nudo {int(d.bus)}: {d.p_n_mw:.1f} MW / {d.e_n_mwh:.1f} MWh" for d in design.itertuples())
        else:
            capex, om, life, degr, detail = 0.0, 0.0, 1, 0.0, ""
        inv = inv_h if key in HYBRIDS else (annualized_cost(capex, 0.0, rate, life) if capex else 0.0)
        d_energy = energy[key] - energy["sin_actuar"]
        d_losses = losses_eur[key] - losses_eur["sin_actuar"]
        n_viol = violation_hours(t)
        rows.append({
            "anio": year, "alternativa": LABEL[key], "clave": key,
            "inversion_eur": capex, "vida_util_anios": life if capex else None,
            "inversion_anualizada_eur_anio": inv, "om_eur_anio": om, "degradacion_eur_anio": degr,
            "energia_eur_anio": energy[key], "delta_energia_eur_anio": d_energy,
            "delta_perdidas_eur_anio": d_losses, "arbitraje_eur_anio": d_energy - d_losses,
            "flexibilidad_mwh_anio": flex_mwh[key], "desplazamiento_ve_mwh_anio": shift_mwh[key],
            "flexibilidad_eur_anio": flex_pay[key],
            "coste_anual_red_eur_anio": inv + om + degr + d_losses + flex_pay[key],
            "coste_anual_con_arbitraje_eur_anio": inv + om + degr + d_energy + flex_pay[key],
            "perdidas_mwh_anio": float(t["horas"].perdidas_mw.sum() * dt * per_year),
            "carga_max_pct": float(max(t["lineas"].carga_pct.max(), t["trafos"].carga_pct.max())),
            "horas_elemento_con_violacion": n_viol, "resuelve": n_viol == 0,
            "tasa_descuento": rate, "detalle": detail,
        })
    return pd.DataFrame(rows)


def periodo(runs: dict) -> str:
    """Devuelve 'día' con un día simulado (24 h) o 'año' con el año completo (8760 h)."""
    return "año" if year_factor(runs) == 1 else "día"


def technical_table(year: str, runs: dict) -> pd.DataFrame:
    """Indicadores técnicos del periodo simulado (día o año) por escenario."""
    rows = []
    for key, r in runs.items():
        t, dt = r["tables"], r["sc"]["time"]["timestep_hours"]
        h, tr = t["horas"], t["trafos"]
        rows.append({
            "anio": year, "escenario": LABEL[key], "clave": key,
            "linea_max_pct": t["lineas"].carga_pct.max(), "trafo_max_pct": tr.carga_pct.max(),
            "horas_sobrecarga": len(set(t["lineas"].hora[t["lineas"].sobrecarga]) | set(tr.hora[tr.sobrecarga])),
            "v_min_pu": h.v_min_mt_pu.min(), "v_max_pu": h.v_max_mt_pu.max(),
            "horas_flujo_inverso": int(tr.groupby("hora").flujo_inverso.any().sum()),
            "horas_toma_en_tope": int(tr.groupby("hora").toma_en_tope.any().sum()),
            "punta_subestacion_mw": h.p_subestacion_mw.max(),
            "perdidas_mwh_periodo": h.perdidas_mw.sum() * dt,
        })
    return pd.DataFrame(rows)
