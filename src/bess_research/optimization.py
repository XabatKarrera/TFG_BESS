"""Modelo MILP de ubicación, dimensionado y operación de baterías (Pyomo).

Decisiones:
- Ubicación y tamaño (comunes a todas las horas): y[c] ∈ {0,1}, P_n[c] (MW), E_n[c] (MWh).
- Operación horaria: P_ch[c,t], P_dis[c,t] >= 0, u[c,t] ∈ {0,1}, energía E[c,t].

Información supuesta: previsión perfecta de demanda, PV y precios en todo el horizonte
(un único escenario determinista). La red entra mediante la linealización de
linearization.py; la solución es óptima para ESE modelo lineal, no para el AC.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pyomo.environ as pyo

from .linearization import Linearization
from .network import bus_demand_mw


def annuity_factor(rate: float, years: int) -> float:
    return rate / (1 - (1 + rate) ** -years)


def shift_windows(index, window) -> np.ndarray:
    """Noche a la que pertenece cada hora para el desplazamiento del VE (-1 = fuera de la ventana).

    ``window = [inicio, fin)`` en horas locales (Europe/Madrid). Si inicio > fin, la ventana cruza
    medianoche (p. ej. [20, 8]: de 20:00 a 07:59 del día siguiente). Las horas de una misma ventana
    comparten número: la energía desplazada se compensa dentro de esa noche.
    """
    a, b = (int(x) for x in window)
    if not (0 <= a <= 23 and 1 <= b <= 24 and a != b):
        raise ValueError(f"ev_shift.window debe ser [inicio, fin] en horas (0-24) distintas; es {window}")
    idx = pd.DatetimeIndex(index)
    loc = idx.tz_convert("Europe/Madrid") if idx.tz is not None else idx
    h = loc.hour.to_numpy()
    inside = ((h >= a) & (h < b)) if a < b else ((h >= a) | (h < b))
    night = pd.factorize((loc - pd.Timedelta(hours=a)).normalize())[0]
    return np.where(inside, night, -1)


def build_model(lin: Linearization, profiles: pd.DataFrame, sc: dict, net=None) -> pyo.ConcreteModel:
    bat, cost, lim = sc["battery"], sc["costs"], sc["limits"]
    dt = float(sc["time"]["timestep_hours"])
    T, C = len(profiles), len(lin.candidates)
    B, R = lin.v0.shape[1], lin.loading0.shape[1]
    price = profiles["price_eur_mwh"].to_numpy()

    # Coste de inversión prorrateado al horizonte simulado: anualidad × (T·Δt / 8760 h).
    # Con 24 h es anualidad / 365 (como antes); con el año completo, la anualidad entera.
    # Peso de cada hora (días representativos: nº de días del año que representa; si no, 1)
    w = profiles["weight"].to_numpy(dtype=float) if "weight" in profiles else np.ones(T)
    horizon = float(w.sum()) * dt / 8760.0
    daily = annuity_factor(cost["discount_rate"], cost["lifetime_years"]) * horizon
    # O&M fijo (fracción del capex al año, NREL ATB), igual que en comparacion.py;
    # va en una expresión aparte para no mezclarlo con la anualidad de la inversión.
    om_daily = float(cost.get("om_pct_capex_year", 0.0)) * horizon

    m = pyo.ConcreteModel("bess_siting_sizing")
    m.C, m.T, m.B, m.R = pyo.RangeSet(0, C - 1), pyo.RangeSet(0, T - 1), pyo.RangeSet(0, B - 1), pyo.RangeSet(0, R - 1)
    m.TE = pyo.RangeSet(0, T)  # instantes de energía (T + 1)

    pmax, emax = bat["p_max_mw"], bat["e_max_mwh"]
    eta_c, eta_d = bat["efficiency_charge"], bat["efficiency_discharge"]

    # Decisiones de inversión
    m.y = pyo.Var(m.C, domain=pyo.Binary)
    m.Pn = pyo.Var(m.C, bounds=(0, pmax))
    m.En = pyo.Var(m.C, bounds=(0, emax))
    # Operación
    m.Pch = pyo.Var(m.C, m.T, bounds=(0, pmax))
    m.Pdis = pyo.Var(m.C, m.T, bounds=(0, pmax))
    # Flexibilidad de demanda (opcional): reducción de carga en nudos candidatos, con coste por MWh.
    # Para la red equivale a una inyección en el nudo; no pasa por la batería.
    flex = sc.get("flexibility") or {}
    flex_on = bool(flex.get("enabled", False))
    if flex_on:
        flex_buses = {int(b) for b in (flex.get("buses") or lin.candidates)}
        fuera = flex_buses - {int(b) for b in lin.candidates}
        if fuera:
            raise ValueError(f"flexibility.buses debe estar entre battery.candidate_buses; sobran {sorted(fuera)}")
        flex_max = float(flex["max_mw"])
        # Tope físico: la reducción no puede superar la demanda del nudo en esa hora (por la fracción
        # f = flexibility.max_share_of_load; con load_categories, solo la demanda de esas categorías).
        # Sin él, el modelo "reduce" más de lo que el nudo consume: una inyección imposible.
        if net is None:
            raise ValueError("flexibility.enabled: build_model necesita la red (net) para acotar la "
                             "reducción a la demanda del nudo")
        share = float(flex.get("max_share_of_load", 1.0))
        if not 0.0 <= share <= 1.0:
            raise ValueError(f"flexibility.max_share_of_load debe estar entre 0 y 1; es {share}")
        dem = bus_demand_mw(net, profiles, [int(b) for b in lin.candidates], flex.get("load_categories") or None)
        ub = np.where([int(b) in flex_buses for b in lin.candidates], np.minimum(flex_max, share * dem), 0.0)
        m.Pflex = pyo.Var(m.C, m.T, bounds=lambda m, c, t: (0, float(ub[t, c])))
    # Desplazamiento de la recarga del VE (opcional, D32): la recarga de las categorías de ev_shift
    # se retrasa (Pdn) o se recoloca (Pup) dentro de la ventana nocturna, con la misma energía cada
    # noche. Como una batería sin inversión ni pérdidas, acotada por la propia recarga del nudo.
    shift = sc.get("ev_shift") or {}
    shift_on = bool(shift.get("enabled", False))
    if shift_on:
        if net is None:
            raise ValueError("ev_shift.enabled: build_model necesita la red (net) para conocer la recarga del VE")
        s_buses = {int(b) for b in (shift.get("buses") or lin.candidates)}
        fuera = s_buses - {int(b) for b in lin.candidates}
        if fuera:
            raise ValueError(f"ev_shift.buses debe estar entre battery.candidate_buses; sobran {sorted(fuera)}")
        k = float(shift.get("k", 1.5))
        if k < 1.0:
            raise ValueError(f"ev_shift.k debe ser >= 1; es {k}")
        night = shift_windows(profiles.index, shift.get("window", [0, 8]))
        ev = bus_demand_mw(net, profiles, [int(b) for b in lin.candidates],
                           list(shift.get("categories") or ["ve_hogar_gestionada"]))
        on = np.array([int(b) in s_buses for b in lin.candidates])[None, :] & (night >= 0)[:, None]
        dn_ub = np.where(on, ev, 0.0)                                          # no se retrasa más de lo que carga
        up_ub = np.where(on, np.maximum(k * ev.max(axis=0)[None, :] - ev, 0.0), 0.0)   # tope de los cargadores
        m.Pdn = pyo.Var(m.C, m.T, bounds=lambda m, c, t: (0, float(dn_ub[t, c])))
        m.Pup = pyo.Var(m.C, m.T, bounds=lambda m, c, t: (0, float(up_ub[t, c])))
        groups: dict[int, list[int]] = {}
        for t, g in enumerate(night):
            if g >= 0:
                groups.setdefault(int(g), []).append(t)
        m.N = pyo.Set(initialize=sorted(groups))
        m.shift_balance = pyo.Constraint(m.C, m.N, rule=lambda m, c, g:
                                         sum(m.Pup[c, t] - m.Pdn[c, t] for t in groups[g]) == 0)
    # Binarias horarias de carga/descarga: opcionales (battery.relax_complementarity)
    relax = bool(bat.get("relax_complementarity", False))
    if not relax:
        m.u = pyo.Var(m.C, m.T, domain=pyo.Binary)      # 1 = carga, 0 = descarga/reposo
    m.E = pyo.Var(m.C, m.TE, domain=pyo.NonNegativeReals)
    # Holguras (penalizadas) para que el caso base sea factible aunque viole límites
    m.sv_lo = pyo.Var(m.B, m.T, domain=pyo.NonNegativeReals)
    m.sv_hi = pyo.Var(m.B, m.T, domain=pyo.NonNegativeReals)
    # Carga: holgura dentro del presupuesto anual B (sl: sin coste, acotada por el tope físico)
    # y fuera de él (sx: muy penalizada; si se usa, cumplir el criterio no es factible)
    hard = float(lim.get("loading_hard_max_percent", 100.0))
    m.sl = pyo.Var(m.R, m.T, bounds=(0, max(hard - float(lim["loading_max_percent"]), 0.0)))
    m.sx = pyo.Var(m.R, m.T, domain=pyo.NonNegativeReals)

    def p_net(m, c, t):  # inyección neta a la red (descarga positiva)
        return (m.Pdis[c, t] - m.Pch[c, t] + (m.Pflex[c, t] if flex_on else 0)
                + (m.Pdn[c, t] - m.Pup[c, t] if shift_on else 0))

    # Inversión
    m.max_sites = pyo.Constraint(expr=sum(m.y[c] for c in m.C) <= bat["max_sites"])
    m.pn_site = pyo.Constraint(m.C, rule=lambda m, c: m.Pn[c] <= pmax * m.y[c])
    m.en_site = pyo.Constraint(m.C, rule=lambda m, c: m.En[c] <= emax * m.y[c])
    m.dur_min = pyo.Constraint(m.C, rule=lambda m, c: m.En[c] >= bat["e_to_p_min_h"] * m.Pn[c])
    m.dur_max = pyo.Constraint(m.C, rule=lambda m, c: m.En[c] <= bat["e_to_p_max_h"] * m.Pn[c])

    # Operación: límites de potencia y exclusión carga/descarga
    m.ch_rating = pyo.Constraint(m.C, m.T, rule=lambda m, c, t: m.Pch[c, t] <= m.Pn[c])
    m.dis_rating = pyo.Constraint(m.C, m.T, rule=lambda m, c, t: m.Pdis[c, t] <= m.Pn[c])
    if not relax:  # sin binarias es exacta si cargar y descargar a la vez nunca compensa (η < 1, degradación > 0)
        m.ch_mode = pyo.Constraint(m.C, m.T, rule=lambda m, c, t: m.Pch[c, t] <= pmax * m.u[c, t])
        m.dis_mode = pyo.Constraint(m.C, m.T, rule=lambda m, c, t: m.Pdis[c, t] <= pmax * (1 - m.u[c, t]))

    # Balance de energía, límites de SOC, SOC inicial = final
    m.balance = pyo.Constraint(m.C, m.T, rule=lambda m, c, t:
                               m.E[c, t + 1] == m.E[c, t] + eta_c * m.Pch[c, t] * dt - m.Pdis[c, t] / eta_d * dt)
    m.e_min = pyo.Constraint(m.C, m.TE, rule=lambda m, c, t: m.E[c, t] >= bat["soc_min"] * m.En[c])
    m.e_max = pyo.Constraint(m.C, m.TE, rule=lambda m, c, t: m.E[c, t] <= bat["soc_max"] * m.En[c])
    m.e_init = pyo.Constraint(m.C, rule=lambda m, c: m.E[c, 0] == bat["soc_initial"] * m.En[c])
    m.e_final = pyo.Constraint(m.C, rule=lambda m, c: m.E[c, T] == bat["soc_initial"] * m.En[c])
    # Días representativos (B7): los días no son consecutivos; cada uno empieza y acaba con soc_initial
    if "weight" in profiles:
        steps = int(round(24 / dt))
        if T % steps:
            raise ValueError("Con días representativos el horizonte debe ser un número entero de días")
        m.DS = pyo.Set(initialize=list(range(steps, T, steps)))
        m.e_day = pyo.Constraint(m.C, m.DS, rule=lambda m, c, k: m.E[c, k] == bat["soc_initial"] * m.En[c])

    # Red linealizada
    # Desviación respecto al punto de linealización
    def dp(m, c, t):
        return p_net(m, c, t) - lin.p_ref[t, c]

    def v_expr(m, b, t):
        return lin.v0[t, b] + sum(lin.dv[t, b, c] * dp(m, c, t) for c in m.C)

    def load_expr(m, r, t):
        return lin.loading0[t, r] + sum(lin.dloading[t, r, c] * dp(m, c, t) for c in m.C)

    # Margen de seguridad frente al error de linealización (se comprueba después en AC)
    vm = sc["linearization"].get("voltage_margin_pu", 0.0)
    m.v_lo = pyo.Constraint(m.B, m.T, rule=lambda m, b, t: v_expr(m, b, t) >= lim["v_min_pu"] + vm - m.sv_lo[b, t])
    m.v_hi = pyo.Constraint(m.B, m.T, rule=lambda m, b, t: v_expr(m, b, t) <= lim["v_max_pu"] - vm + m.sv_hi[b, t])
    lmax = float(lim["loading_max_percent"])
    if lin.dloading_p is not None:
        # Carga con signo (ver linearization.py): |L_P| <= sqrt(L_max² - L_Q0²), en los dos sentidos
        # Margen frente al error de linealización (como voltage_margin_pu), en puntos de carga
        lm = lmax - sc["linearization"].get("loading_margin_percent", 0.0)
        cap = np.sqrt(np.maximum(lm ** 2 - lin.loading_q0 ** 2, 0.0))
        if sc["linearization"].get("margin_only_where_needed", False):
            # El error de linealización es nulo en el punto de linealización: un elemento que ya cumple
            # el límite no se obliga a bajar de su carga actual (sí se limita lo que suba).
            cap_lim = np.sqrt(np.maximum(lmax ** 2 - lin.loading_q0 ** 2, 0.0))
            l0 = np.abs(np.asarray(lin.loading_p0))
            cap = np.where(l0 > cap_lim, cap, np.maximum(cap, np.minimum(l0, cap_lim)))

        def lp_expr(m, r, t):
            return lin.loading_p0[t, r] + sum(lin.dloading_p[t, r, c] * dp(m, c, t) for c in m.C)

        m.loading = pyo.Constraint(m.R, m.T, rule=lambda m, r, t: lp_expr(m, r, t) <= cap[t, r] + m.sl[r, t] + m.sx[r, t])
        m.loading_rev = pyo.Constraint(m.R, m.T, rule=lambda m, r, t: lp_expr(m, r, t) >= -cap[t, r] - m.sl[r, t] - m.sx[r, t])
    else:  # linealización antigua, sin parte activa con signo
        m.loading = pyo.Constraint(m.R, m.T, rule=lambda m, r, t: load_expr(m, r, t) <= lmax + m.sl[r, t] + m.sx[r, t])

    # Presupuesto anual de sobrecarga por elemento, escalado al horizonte simulado
    budget = float(lim.get("overload_budget_pct_h", 0.0)) * horizon
    m.overload_budget = pyo.Constraint(m.R, rule=lambda m, r: sum(w[t] * m.sl[r, t] * dt for t in m.T) <= budget)

    # Potencia importada de la red externa (incluye la variación linealizada de pérdidas)
    m.p_grid = pyo.Expression(m.T, rule=lambda m, t: lin.p_grid0[t] + sum(lin.dp_grid[t, c] * dp(m, c, t) for c in m.C))

    energy_cost = sum(w[t] * price[t] * m.p_grid[t] * dt for t in m.T)
    inversion = sum(cost["capex_energy_eur_per_mwh"] * m.En[c] + cost["capex_power_eur_per_mw"] * m.Pn[c]
                        + cost["capex_fixed_eur_per_site"] * m.y[c] for c in m.C)
    capex = daily * inversion
    om_cost = om_daily * inversion
    degradation = cost["degradation_eur_per_mwh"] * sum(w[t] * m.Pdis[c, t] * dt for c in m.C for t in m.T)
    penalty = (cost["penalty_voltage_eur_per_pu_h"] * sum(w[t] * (m.sv_lo[b, t] + m.sv_hi[b, t]) * dt for b in m.B for t in m.T)
               + cost["penalty_loading_eur_per_percent_h"] * sum(w[t] * m.sx[r, t] * dt for r in m.R for t in m.T))

    m.energy_cost = pyo.Expression(expr=energy_cost)
    m.capex_daily = pyo.Expression(expr=capex)
    m.om_daily = pyo.Expression(expr=om_cost)
    m.degradation = pyo.Expression(expr=degradation)
    m.penalty = pyo.Expression(expr=penalty)
    # Coste para la red: el precio de la flexibilidad. La energía no consumida la habría comprado el
    # cliente, no la red, así que se neutraliza su "ahorro" en energy_cost sumando el precio horario.
    flex_cost = (sum((float(flex["price_eur_mwh"]) + price[t]) * m.Pflex[c, t] * dt * w[t]
                     for c in m.C for t in m.T)) if flex_on else 0.0
    m.flex_cost = pyo.Expression(expr=flex_cost)
    # Desplazamiento del VE: pago al agregador por MWh retrasado (Pdn). La recarga es energía del
    # cliente: se neutraliza en energy_cost como en la flexibilidad (+precio·Pdn − precio·Pup).
    shift_cost = (sum((float(shift.get("price_eur_mwh", 0.0)) + price[t]) * m.Pdn[c, t] * dt * w[t]
                      - price[t] * m.Pup[c, t] * dt * w[t] for c in m.C for t in m.T)) if shift_on else 0.0
    m.shift_cost = pyo.Expression(expr=shift_cost)
    m.obj = pyo.Objective(expr=energy_cost + capex + om_cost + degradation + penalty + flex_cost + shift_cost,
                          sense=pyo.minimize)
    # Diseño fijo (battery.fixed_design, B7): comprueba en el año completo un plan obtenido de otra
    # forma (p. ej. con días representativos). Fija emplazamientos y tamaños; la operación sigue libre.
    fixed = bat.get("fixed_design") or []
    if fixed:
        sizes = {int(d["bus"]): d for d in fixed}
        fuera = set(sizes) - {int(b) for b in lin.candidates}
        if fuera:
            raise ValueError(f"battery.fixed_design: nudos fuera de candidate_buses: {sorted(fuera)}")
        for c in m.C:
            d = sizes.get(int(lin.candidates[c]))
            m.y[c].fix(1 if d else 0)
            m.Pn[c].fix(float(d["p_n_mw"]) if d else 0.0)
            m.En[c].fix(float(d["e_n_mwh"]) if d else 0.0)
    return m


def fix_no_battery(m: pyo.ConcreteModel) -> None:
    """Caso base: prohíbe instalar baterías (mismo modelo, mismas hipótesis)."""
    for c in m.C:
        m.y[c].fix(0)
        m.Pn[c].fix(0.0)  # también con battery.fixed_design (B7)
        m.En[c].fix(0.0)


def fix_sites(m: pyo.ConcreteModel, lin: Linearization, buses) -> None:
    """Fija los emplazamientos: batería en ``buses`` y en ningún otro candidato.

    Los tamaños y la operación siguen libres. Se usa en la segunda fase del bucle de
    linealización sucesiva, para re-linealizar alrededor de la operación de estos sitios.
    """
    buses = {int(b) for b in buses}
    for c in m.C:
        m.y[c].fix(1 if int(lin.candidates[c]) in buses else 0)


def available_solvers() -> dict[str, bool]:
    """Solvers MILP comprobados: HiGHS (highspy) y Gurobi (gurobipy + licencia)."""
    return {name: bool(pyo.SolverFactory(name).available(exception_flag=False))
            for name in ("appsi_highs", "gurobi_direct")}


def solve(m: pyo.ConcreteModel, solver: str = "appsi_highs", mip_gap: float = 1e-4,
          time_limit_s: float = 120, tee: bool = False) -> dict:
    """Resuelve el modelo y carga la solución.

    Si se agota el tiempo pero hay solución factible, la acepta con un aviso y el hueco
    alcanzado (con el año completo, certificar el óptimo exacto puede llevar horas).
    """
    opt = pyo.SolverFactory(solver)
    if solver == "appsi_highs":
        opt.config.mip_gap = mip_gap
        opt.config.time_limit = time_limit_s
    elif solver == "gurobi_direct":
        opt.options["MIPGap"] = mip_gap
        opt.options["TimeLimit"] = time_limit_s
    res = opt.solve(m, load_solutions=False, tee=tee)
    tc = res.solver.termination_condition
    has_sol = len(res.solution) > 0
    if tc == pyo.TerminationCondition.optimal or (tc == pyo.TerminationCondition.maxTimeLimit and has_sol):
        m.solutions.load_from(res)
    else:
        raise RuntimeError(f"{solver}: terminación {tc}" + ("" if has_sol else " (sin solución factible)"))
    lb, ub = res.problem.lower_bound, res.problem.upper_bound
    try:
        gap = abs(ub - lb) / max(abs(ub), 1e-9)
    except TypeError:
        gap = float("nan")
    if tc != pyo.TerminationCondition.optimal:
        print(f"[solver] {solver}: límite de tiempo ({time_limit_s:.0f} s); se toma la mejor solución, "
              f"hueco {gap:.3%}")
    return {"solver": solver, "termination": str(tc), "objective_eur": pyo.value(m.obj), "gap": gap}


def _pnet_value(m: pyo.ConcreteModel, c, t) -> float:
    """Inyección neta de un candidato en una hora: descarga − carga + reducción de demanda."""
    v = pyo.value(m.Pdis[c, t] - m.Pch[c, t])
    v += pyo.value(m.Pflex[c, t]) if hasattr(m, "Pflex") else 0.0
    return v + pyo.value(m.Pdn[c, t] - m.Pup[c, t]) if hasattr(m, "Pdn") else v


def net_injections(m: pyo.ConcreteModel) -> np.ndarray:
    """Inyección neta [T, C] de la solución (descarga positiva)."""
    return np.array([[_pnet_value(m, c, t) for c in m.C] for t in m.T])


def extract(m: pyo.ConcreteModel, lin: Linearization, profiles: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tablas de resultados: diseño por candidato y operación horaria."""
    design = pd.DataFrame(
        {
            "bus": lin.candidates,
            "installed": [round(pyo.value(m.y[c])) for c in m.C],
            "p_n_mw": [pyo.value(m.Pn[c]) for c in m.C],
            "e_n_mwh": [pyo.value(m.En[c]) for c in m.C],
        }
    )
    rows = []
    for c in m.C:
        en = pyo.value(m.En[c])
        for t in m.T:
            rows.append(
                {
                    "time": profiles.index[t],
                    "bus": lin.candidates[c],
                    "p_charge_mw": pyo.value(m.Pch[c, t]),
                    "p_discharge_mw": pyo.value(m.Pdis[c, t]),
                    # p_flex_mw: reducción NETA de demanda que ve la red (corte + desplazamiento; negativa
                    # si se recoloca recarga). La usan la validación AC y el diagnóstico.
                    "p_flex_mw": ((pyo.value(m.Pflex[c, t]) if hasattr(m, "Pflex") else 0.0)
                                  + (pyo.value(m.Pdn[c, t] - m.Pup[c, t]) if hasattr(m, "Pdn") else 0.0)),
                    # Componentes, para los costes: corte puro y desplazamiento del VE
                    "p_curtail_mw": pyo.value(m.Pflex[c, t]) if hasattr(m, "Pflex") else 0.0,
                    "p_shift_dn_mw": pyo.value(m.Pdn[c, t]) if hasattr(m, "Pdn") else 0.0,
                    "p_shift_up_mw": pyo.value(m.Pup[c, t]) if hasattr(m, "Pup") else 0.0,
                    "energy_start_mwh": pyo.value(m.E[c, t]),
                    "energy_end_mwh": pyo.value(m.E[c, t + 1]),
                    "soc_end": pyo.value(m.E[c, t + 1]) / en if en > 1e-9 else np.nan,
                    "charging_mode": (round(pyo.value(m.u[c, t])) if hasattr(m, "u")
                                      else int(pyo.value(m.Pch[c, t]) > 1e-9)),
                }
            )
    return design, pd.DataFrame(rows)


def linear_voltages(m: pyo.ConcreteModel, lin: Linearization) -> np.ndarray:
    """Tensiones [T, B] que predice el modelo lineal para la solución obtenida."""
    T, B = lin.v0.shape
    out = lin.v0.copy()
    for t in range(T):
        pnet = np.array([_pnet_value(m, c, t) for c in m.C])
        out[t] += lin.dv[t] @ (pnet - lin.p_ref[t])
    return out

