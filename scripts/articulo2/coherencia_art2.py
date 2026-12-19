"""Artículo 2 · SEGAN · Fase 6.4: coherencia entre el texto y los resultados (no simula nada).

Cada comprobación recalcula una cifra (o un grupo de cifras) a partir de los CSV de results/articulo2, la escribe con
el mismo formato que el texto (redondeo half-up) y busca la frase resultante en los .tex (espacios normalizados).
  OK      la frase con las cifras recalculadas aparece en el texto
  DIFF    no aparece: o la cifra del texto está mal o la frase se ha reescrito (se imprime lo esperado)
  SINTEX  no se han encontrado los .tex: solo se imprime el valor recalculado
  ERROR   falta un fichero o una columna
Salida: results/articulo2/coherencia_art2.csv y un resumen en pantalla.
Uso: python scripts/articulo2/coherencia_art2.py [--tex paper/articulo2]
"""
from __future__ import annotations

import argparse
import re
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("results/articulo2")
Z1, Z1AG, Z1T23 = "tray2_2c_va_ac_n2000", "tray2_2c_va_ac_th1_agrresve_uno_n2000", "tray2_2c_va_ac_th0.667_agrresve_uno_n2000"
Z1FIJA, Z2, Z2AG, Z2FIJA = "tray2_2c_ac_n2000", "tray2_z2_2c_va_ws_ac_n2000", "tray2_z2_2c_va_ws_ac_th1_agrresve_uno_n2000", "tray2_z2_2c_ws_ac_n2000"
SEMILLAS = (Z1, "tray2_2c_va_ac_s2027_n2000", "tray2_2c_va_ac_s2028_n2000", "tray2_2c_va_ac_s2029_n2000")
PS = (0.70, 0.75, 0.80, 0.85, 0.90, 0.95)
# Fase 8 (tanda_fase8.sh): margen de la ventana y escalado de costes
Z1VW05, Z1VW0, Z1CN, Z1CT = "tray2_2c_va_vw0.5_ac_n2000", "tray2_2c_va_vw0_ac_n2000", "tray2_2c_va_cn_ac_n2000", "tray2_2c_va_ct_ac_n2000"
Z2VW05, Z2VW0 = "tray2_z2_2c_va_ws_vw0.5_ac_n2000", "tray2_z2_2c_va_ws_vw0_ac_n2000"
EST = "cubre_estricto"
PAB, UNI = "pay_as_bid", "uniforme"


def r(x: float, n: int = 2) -> str:
    """Redondeo half-up, como se redondea a mano en el texto."""
    return str(Decimal(str(float(x))).quantize(Decimal(1).scaleb(-n), rounding=ROUND_HALF_UP))


def pct(x: float, n: int = 0) -> str:
    return r(100 * x, n)


@lru_cache(maxsize=None)
def sorteos(caso: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"{caso}_sorteos.csv")


def P(caso: str, anio: int, bat: bool = False, regla: str = PAB, col: str = "cubre") -> float:
    L = sorteos(caso)
    return float(L[(L.anio == anio) & (L.con_bateria == bat) & (L.regla == regla)][col].mean())


def M(caso: str, anio: int, bat: bool = False, regla: str = PAB) -> float:
    L = sorteos(caso)
    return float(L[(L.anio == anio) & (L.con_bateria == bat) & (L.regla == regla)].m.median())


def fuera(caso: str, anio: int) -> float:
    L = sorteos(caso)
    g = L[(L.anio == anio) & (~L.con_bateria) & (L.regla == PAB)]
    return float((g.n_eventos_fuera > 0).mean())


def sin_nec(caso: str) -> pd.Series:
    L = sorteos(caso)
    v = L[(~L.con_bateria) & (L.regla == PAB)].pivot(index="sorteo", columns="anio", values="V_mw").fillna(0) > 1e-6
    return (~v.cummax(axis=1)).mean()


@lru_cache(maxsize=None)
def curva_df(caso: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"curva_fiabilidad_{caso}.csv")


def curva(caso: str, bat: bool = False, regla: str = PAB, col: str = "anios_aplazamiento", crit: str = "estricto") -> list:
    x = curva_df(caso)
    x = x[(x.criterio_cobertura == crit) & (x.con_bateria == bat) & (x.regla == regla)].set_index("p_min")[col]
    return [x.loc[p] for p in PS]


def precio(caso: str, c: float, kf: float, p: float, bat: bool = False) -> pd.Series:
    x = pd.read_csv(OUT / f"plazo_fallo2_{caso}_precio.csv")
    q = x[(x.regla == PAB) & (x.con_bateria == bat) & np.isclose(x.coste_keur_mwh, c) & np.isclose(x.fijo_keur, kf)
          & np.isclose(x.p_min_conjunta, p)]
    return q.iloc[0]


def ventana(caso: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"ventana{caso[5:]}.csv").set_index("anio")


def resumen(caso: str, anio: int, bat: bool, col: str) -> float:
    x = pd.read_csv(OUT / f"{caso}_resumen.csv")
    return float(x[(x.anio == anio) & (x.con_bateria == bat) & (x.regla == PAB)][col].iloc[0])


def guion(v: list) -> str:
    return "/".join(str(int(a)) for a in v)


def rango(a: float, b: float, f=lambda x: r(x)) -> str:
    return f"{f(a)}--{f(b)}"


# ------------------------------------------------------------------ comprobaciones
def comprobaciones():
    """Cada elemento: (id, sección, plantilla, función que devuelve los valores ya formateados)."""
    C = []

    def add(i, sec, plantilla, f):
        C.append((i, sec, plantilla, f))

    # §3 y §5.1: necesidad AC frente a lineal
    def nec(fn):
        n = pd.read_csv(OUT / fn)
        return n.groupby("anio")[["V_lin", "V_ac"]].max(), n
    add("3-inversa", "§3.1", "({} of {} candidate hours in zone~2)",
        lambda: (lambda n: [str(int((n.inversa == 1).sum())), str(len(n))])(pd.read_csv(OUT / "necesidad_ac_z2.csv")))
    add("5.1-z1", "§5.1", r"(\SI{{{}}}{{MW}} against \SI{{{}}}{{MW}} in 2032, \SI{{{}}}{{MW}} against \SI{{{}}}{{MW}} in 2037)",
        lambda: (lambda d: [r(d.V_lin[2032], 3), r(d.V_ac[2032], 3), r(d.V_lin[2037], 3), r(d.V_ac[2037], 3)])(nec("necesidad_ac_trayectoria.csv")[0]))
    add("5.1-z2", "§5.1", r"(\SI{{{}}}{{MW}} against \SI{{{}}}{{MW}} in 2032, \SI{{{}}}{{MW}} against \SI{{{}}}{{MW}} in 2037)",
        lambda: (lambda d: [r(d.V_lin[2032], 3), r(d.V_ac[2032], 3), r(d.V_lin[2037], 3), r(d.V_ac[2037], 3)])(nec("necesidad_ac_z2.csv")[0]))
    add("5.1-z1-rango", "§5.1", r"zone~1 the AC need is {}\% below the linear estimate",
        lambda: (lambda d: [rango(*(lambda s: (s.min(), s.max()))(100 * (1 - d.V_ac / d.V_lin)[d.V_ac > 1e-6]), lambda x: r(x, 0))])(nec("necesidad_ac_trayectoria.csv")[0]))
    add("5.1-z2-rango", "§5.1", r"zone~2 the AC need is {}\% above the linear estimate",
        lambda: (lambda d: [rango(*(lambda s: (s.min(), s.max()))(100 * (d.V_ac / d.V_lin - 1)[d.V_ac > 1e-6]), lambda x: r(x, 0))])(nec("necesidad_ac_z2.csv")[0]))

    # §4, Tabla de necesidad
    def fila_nec(t):
        out = []
        for fn, fr in (("necesidad_ac_trayectoria.csv", "reserva_van.csv"), ("necesidad_ac_z2.csv", "reserva_z2.csv")):
            n = pd.read_csv(OUT / fn)
            V = n[n.anio == t].V_ac.max() if (n.anio == t).any() else 0.0
            h = int((n[n.anio == t].V_ac > 1e-6).sum())
            R = pd.read_csv(OUT / fr).groupby("anio").reserva_keur.sum().get(t, np.nan)
            out += (["--", "--", "--"] if V < 1e-6 else [r(V), f"{h:<3}".rstrip(), r(R, 1)])
        return out
    for t in (2029, 2032, 2034, 2037):
        add(f"4-tabnec-{t}", "§4 Tabla need", f"{t} & {{}} & {{}} & {{}} & {{}} & {{}} & {{}}", lambda t=t: fila_nec(t))

    # §5.2 zona 1
    add("5.2-ventana", "§5.2", r"198\,h until 2031, {}\,h in 2032, {}\,h in 2034 and {}\,h in 2037",
        lambda: [str(int(ventana(Z1).horas[t])) for t in (2032, 2034, 2037)])
    add("5.2-KSRAD", "§5.2", r"from {} to \SI{{{}}}{{\keur/MW.yr}}",
        lambda: [r(ventana(Z1).K_SRAD_keur_mw[2029], 1), r(ventana(Z1).K_SRAD_keur_mw[2037], 1)])
    add("5.2-P97", "§5.2", "stays above {} until 2031",
        lambda: ["0.97" if min(P(Z1, t) for t in (2029, 2030, 2031)) > 0.97 else "NO"])
    add("5.2-P", "§5.2", "falls: {} in 2032, {} in 2033, {} in 2034 and {} in 2037",
        lambda: [r(P(Z1, t)) for t in (2032, 2033, 2034, 2037)])
    add("5.2-curva", "§5.2 / Tabla 4", "Central (AC, $\\delta=0.2$, $p_{{\\mathrm{{del}}}}=0.95$) & {} & {} & {} & {} & {} & {}",
        lambda: [str(int(v)) for i, v in enumerate(curva(Z1)) if PS[i] != 0.75] + [r(curva(Z1, col="m_van_med")[4], 3)])
    add("5.2-curva-txt", "§5.2", "five years of deferral (reinforcement in 2034) for\n$p_{{\\min}}=0.70$--0.75, four for 0.80--0.90 and three for {}",
        lambda: ["0.95" if guion(curva(Z1)) == "5/5/4/4/4/3" else "CURVA " + guion(curva(Z1))])
    add("5.2-semillas", "§5.2 / Tabla 4", "Four seeds (range) & {} & {} & {} & {} & {} & --",
        lambda: (lambda c: [(f"{int(min(v))}--{int(max(v))}" if min(v) != max(v) else str(int(v[0])))
                            for i, v in enumerate(zip(*c)) if PS[i] != 0.75])([curva(s) for s in SEMILLAS]))
    add("5.2-fija", "§5.2 / Tabla 4", "Fixed 2025 window & {} & {} & {} & {} & {} & --",
        lambda: [str(int(v)) for i, v in enumerate(curva(Z1FIJA)) if PS[i] != 0.75])
    add("5.2-fuera", "§5.2", "from 2032: {}\\% of the draws have an event outside the window that year, {}\\% in 2033, {}\\% in 2034",
        lambda: [pct(fuera(Z1FIJA, t)) for t in (2032, 2033, 2034)])
    add("5.2-misma", "§5.2", "coverage is\n{} in 2032 and {} in 2033 with either window",
        lambda: [r(P(Z1, 2032)) if r(P(Z1, 2032)) == r(P(Z1FIJA, 2032)) else "DISTINTA",
                 r(P(Z1, 2033)) if r(P(Z1, 2033)) == r(P(Z1FIJA, 2033)) else "DISTINTA"])
    add("5.2-mvan", "§5.2", "$m_{{\\mathrm{{NPV}}}}$ is {} for\n$p_{{\\min}}\\leq0.75$, {} for 0.80--0.90 and {} for 0.95 under PAB ({} under uniform pricing)",
        lambda: (lambda m, u: [r(m[0]), r(m[2]), r(m[5]), rango(min(u), max(u))])(curva(Z1, col="m_van_med"), curva(Z1, regla=UNI, col="m_van_med")))
    add("5-abs-m", "Resumen / §5 / §8", "keeping {}\\% of the deferral value",
        lambda: (lambda m: [rango(min(m), max(m), lambda x: pct(x))])(curva(Z1, col="m_van_med")))

    # §5.2 / Tabla 4: sensibilidades (tanda_sens)
    SENS = [("Linear need", ["tray2_2c_va_lineal_n2000"]),
            ("Demand uncertainty $\\delta=0$ / 0.1 / 0.3", ["tray2_2c_va_ac_d0_n2000", "tray2_2c_va_ac_d0.1_n2000", "tray2_2c_va_ac_d0.3_n2000"]),
            ("Delivery target $p_{\\mathrm{del}}=0.90$ / 0.99", ["tray2_2c_va_ac_obj0.9_n2000", "tray2_2c_va_ac_obj0.99_n2000"]),
            ("Delivery correlation $\\rho\\sim U(0,0)$ / $U(0,0.6)$", ["tray2_2c_va_ac_n2000_rho0", "tray2_2c_va_ac_n2000_rho0.6"]),
            ("PAB margin $\\psi\\sim U(1,2)$", ["tray2_2c_va_ac_psi1-2_n2000"]),
            ("Reserve published at $\\lambda=0.8$ / 0.6", ["tray2_2c_va_ac_lam0.8_n2000", "tray2_2c_va_ac_lam0.6_n2000"]),
            ("Pivotal margin $\\theta=1$, independent bidders", ["tray2_2c_va_ac_th1_n2000"]),
            ("Window from $\\varepsilon=+\\delta/2$ / central forecast", [Z1VW05, Z1VW0]),
            ("Costs not scaled / all scaled with $H_t$", [Z1CN, Z1CT])]
    for et, casos in SENS:
        plantilla = et.replace("{", "{{").replace("}", "}}") + " & {} & {} & {} & {} & {} & {}"
        add(f"T4-{casos[0][9:]}", "Tabla 4", plantilla,
            lambda casos=casos: ["/".join(str(int(curva(c)[i])) for c in casos) for i in range(6) if PS[i] != 0.75]
                                + ["/".join(r(curva(c, col="m_van_med")[4], 3) for c in casos)])
    add("5.2-obj", "§5.2", "raises $m_{{\\mathrm{{NPV}}}}$ from {} to {}",
        lambda: [r(curva(Z1, col="m_van_med")[4]), r(curva("tray2_2c_va_ac_obj0.9_n2000", col="m_van_med")[4])])

    # §5.2 Fase 8: margen de la ventana y escalado de costes
    add("5.2-margen-h", "§5.2", r"({}\,h in 2032 and {}\,h in 2037, against {} and {}\,h)",
        lambda: [str(int(ventana(Z1VW05).horas[2032])), str(int(ventana(Z1VW05).horas[2037])),
                 str(int(ventana(Z1).horas[2032])), str(int(ventana(Z1).horas[2037]))])
    add("5.2-margen-m", "§5.2", "the curve does not change\n($m_{{\\mathrm{{NPV}}}}={}$ at",
        lambda: [r(curva(Z1VW05, col="m_van_med")[4], 3) if curva(Z1VW05) == curva(Z1) else "CURVA " + guion(curva(Z1VW05))])
    add("5.2-central", "§5.2", "it stays at {}\\,h in 2032,\ncoverage that year falls from {} to {}, and the deferral drops to the three years",
        lambda: [str(int(ventana(Z1VW0).horas[2032])), r(P(Z1, 2032, col=EST)),
                 r(P(Z1VW0, 2032, col=EST)) if set(curva(Z1VW0)) == {3} else "CURVA " + guion(curva(Z1VW0))])
    add("5.2-costes", "§5.2", "the curve is {} years in both cases, with $m_{{\\mathrm{{NPV}}}}$ of {} and {} at",
        lambda: [guion(curva(Z1CN)) if curva(Z1CN) == curva(Z1CT) else "DISTINTAS", r(curva(Z1CN, col="m_van_med")[4], 3),
                 r(curva(Z1CT, col="m_van_med")[4], 3)])
    add("5.2-costes-P", "§5.2", "({} to {} that year, and {} to {} in 2035)",
        lambda: (lambda a, b: [r(min(a)), r(max(a)), r(min(b)), r(max(b))])(
            [P(c, 2034, col=EST) for c in (Z1, Z1CN, Z1CT)], [P(c, 2035, col=EST) for c in (Z1, Z1CN, Z1CT)]))
    add("5.6-margen", "§5.6", "the window of 2031 is {}\\,h instead of {}\\,h, coverage that year falls to\n{}",
        lambda: [str(int(ventana(Z2VW05).horas[2031])), str(int(ventana(Z2).horas[2031])), r(P(Z2VW05, 2031, col=EST))])
    add("5.6-central", "§5.6", "coverage in 2031 is {} and there is no deferral at all",
        lambda: [r(P(Z2VW0, 2031, col=EST)) if max(curva(Z2VW0) + curva(Z2VW0, True)) == 0 else "HAY-APLAZAMIENTO"])
    add("S6-z2-margen", "S6", "From $\\varepsilon=+\\delta/2$ & {} & {} & {} & {} & {} & {} & --",
        lambda: [f"{int(a)}/{int(b)}" for a, b in zip(curva(Z2VW05), curva(Z2VW05, True))])

    # §5.3 precio, zona 1
    def tab5(p):
        out = []
        for c, kf in ((3, 10), (10, 10), (23, 0)):
            q = precio(Z1, c, kf, p)
            pr = q.precio_fiabilidad_keur
            out.append(f"{int(q.T_plan) + 1}, {r(q.beneficio_med_keur, 1)}, {'0' if pr < 0.05 else r(pr, 1)}")
        return out
    for p, et in ((0.0, "--"), (0.5, "0.50"), (0.7, "0.70"), (0.8, "0.80"), (0.9, "0.90")):
        add(f"5.3-tab-{et}", "§5.3 Tabla 5", f"{et} & {{}} & {{}} & {{}}", lambda p=p: tab5(p))
    add("5.3-opt", "§5.3", "with an expected benefit of \\SI{{{}}}{{\\keur}}, but it covers every year with\nprobability {} only",
        lambda: (lambda q: [r(q.beneficio_med_keur, 1), r(q.p_conjunta_T)])(precio(Z1, 3, 10, 0.0)))
    add("5.3-09", "§5.3", "requiring 0.9 brings it to 2032 and costs\n\\SI{{{}}}{{\\keur}}, {}\\% of the unconstrained benefit",
        lambda: (lambda a, b: [r(a.precio_fiabilidad_keur, 1), pct(a.precio_fiabilidad_keur / b.beneficio_med_keur)])(precio(Z1, 3, 10, 0.9), precio(Z1, 3, 10, 0.0)))
    add("5.3-conj", "§5.3", "at\n0.9 it allows {} years of deferral, against {}",
        lambda: [{3: "three", 4: "four", 2: "two", 5: "five"}[int(precio(Z1, 3, 10, 0.9).anios_aplazamiento)],
                 {3: "three", 4: "four", 2: "two", 5: "five"}[int(curva(Z1)[4])]])
    add("5.3-coste", "§5.3", "requiring 0.9 costs {} and \\SI{{{}}}{{\\keur}} ({}\\% and {}\\%)",
        lambda: (lambda a, b, a0, b0: [r(a.precio_fiabilidad_keur, 1), r(b.precio_fiabilidad_keur, 1),
                                       pct(a.precio_fiabilidad_keur / a0.beneficio_med_keur), pct(b.precio_fiabilidad_keur / b0.beneficio_med_keur)])(
            precio(Z1, 10, 10, 0.9), precio(Z1, 23, 0, 0.9), precio(Z1, 10, 10, 0.0), precio(Z1, 23, 0, 0.0)))
    add("5.3-rango", "§5.3 / Resumen", "\\SIrange{{{}}}{{{}}}{{\\keur}} or {}\\% of the value",
        lambda: (lambda qs, q0s: [r(min(q.precio_fiabilidad_keur for q in qs), 0), r(max(q.precio_fiabilidad_keur for q in qs), 0),
                                  rango(min(q.precio_fiabilidad_keur / b.beneficio_med_keur for q, b in zip(qs, q0s)),
                                        max(q.precio_fiabilidad_keur / b.beneficio_med_keur for q, b in zip(qs, q0s)), lambda x: pct(x))])(
            [precio(Z1, c, k, 0.9) for c, k in ((3, 10), (10, 10), (23, 0))], [precio(Z1, c, k, 0.0) for c, k in ((3, 10), (10, 10), (23, 0))]))
    add("5.3-076", "§5.3", "already stops in 2034 with a joint reliability of\n{}",
        lambda: [r(precio(Z1, 10, 10, 0.0).p_conjunta_T) if r(precio(Z1, 10, 10, 0.0).p_conjunta_T) == r(precio(Z1, 23, 0, 0.0).p_conjunta_T) else "DISTINTA"])
    add("5.3-politica", "§5.3", "the unconstrained optimum when failure is dear\n({})",
        lambda: ["$c\\geq\\SI{10}{\\keur/MWh}$" if precio(Z1, 10, 10, 0.0).politica == "adelanta" and precio(Z1, 23, 0, 0.0).politica == "adelanta"
                 and all(precio(Z1, c, k, p).politica == "sigue" for c, k in ((3, 10), (10, 10), (23, 0)) for p in (0.8, 0.9)) else "POLITICA"])

    # §5.4 poder de mercado
    add("5.4-ag-P", "§5.4", "coverage falls to {} in 2030 and {} in 2032", lambda: [r(P(Z1AG, 2030)), r(P(Z1AG, 2032))])
    add("5.4-ag-curva", "§5.4", "defers the reinforcement by one year\nfor $p_{{\\min}}=0.70$--0.90 and none at {}",
        lambda: ["0.95" if guion(curva(Z1AG)) == "1/1/1/1/1/0" else "CURVA " + guion(curva(Z1AG))])
    add("5.4-ag-m", "§5.4", "the DSO share is {} in 2031 and {} in 2034. (Its value of {} in 2030",
        lambda: [r(M(Z1AG, 2031)), r(M(Z1AG, 2034)), r(M(Z1AG, 2030))])
    add("5.4-ag-plan", "§5.4", "worth \\SI{{{}}}{{\\keur}}, against\n\\SI{{{}}}{{\\keur}} with independent providers",
        lambda: [r(precio(Z1AG, 3, 10, 0.7).beneficio_med_keur, 1), r(precio(Z1, 3, 10, 0.7).beneficio_med_keur, 1)])
    add("5.4-t23", "§5.4", "barely affects coverage ({} in 2032\nagainst {}) and the deferral ({} years",
        lambda: [r(P(Z1T23, 2032)), r(P(Z1, 2032)), guion(curva(Z1T23))])
    add("5.4-t23-m", "§5.4", "the\nDSO share falls to {} in 2030 and {} in 2031--2033, against {} with independent providers",
        lambda: [r(M(Z1T23, 2030)), rango(min(M(Z1T23, t) for t in (2031, 2032, 2033)), max(M(Z1T23, t) for t in (2031, 2032, 2033))),
                 rango(min(M(Z1, t) for t in (2031, 2032, 2033)), max(M(Z1, t) for t in (2031, 2032, 2033)))])
    add("5.4-uni", "§5.4", "$m_t$ is {} against {} in 2030 and {} against {} in 2034, and from 2031 coverage is also\nhigher ({} against {} in 2032)",
        lambda: [r(M(Z1, 2030)), r(M(Z1, 2030, regla=UNI)), r(M(Z1, 2034)), r(M(Z1, 2034, regla=UNI)), r(P(Z1, 2032)), r(P(Z1, 2032, regla=UNI))])
    add("5.4-uni-curva", "§5.4", "the\nuniform curve is one year shorter at $p_{{\\min}}=0.75$ and {}",
        lambda: ["0.90" if [b - a for a, b in zip(curva(Z1, regla=UNI), curva(Z1))] == [0, 1, 0, 0, 1, 0] else
                 "DIF " + guion([b - a for a, b in zip(curva(Z1, regla=UNI), curva(Z1))])])

    # §5.5 batería
    add("5.5-cartera", "§5.5", "it enters the portfolio in at most\n{}\\% of the draws and changes $P_t(\\text{{cover}})$ by at most {}",
        lambda: [pct(max(resumen(Z1, t, True, "p_bat_en_cartera") for t in range(2029, 2038)), 1),
                 r(max(abs(P(Z1, t, True) - P(Z1, t)) for t in range(2029, 2038)), 3)])
    add("5.5-P", "§5.5", "coverage returns to {} in 2031 and {}\nin 2032", lambda: [r(P(Z1AG, 2031, True)), r(P(Z1AG, 2032, True))])
    add("5.5-curva", "§5.5", "the deferral triples from one to {} years at $p_{{\\min}}=0.90$",
        lambda: [{3: "three", 2: "two", 4: "four"}[int(curva(Z1AG, True)[4])] if int(curva(Z1AG)[4]) == 1 else "NO-UNO"])
    add("5.5-m", "§5.5", "rises\nfrom {} to {}",
        lambda: [rango(min(M(Z1AG, t) for t in (2031, 2032, 2033)), max(M(Z1AG, t) for t in (2031, 2032, 2033))),
                 rango(min(M(Z1AG, t, True) for t in (2031, 2032, 2033)), max(M(Z1AG, t, True) for t in (2031, 2032, 2033)))])
    add("5.5-plan", "§5.5", "is worth \\SI{{{}}}{{\\keur}} instead of \\SI{{{}}}{{\\keur}}, and the price of reliability falls from {} to\n\\SI{{{}}}{{\\keur}}; at 0.9 the plan is worth as much as with independent providers ({} against \\SI{{{}}}{{\\keur}})",
        lambda: [r(precio(Z1AG, 3, 10, 0.7, True).beneficio_med_keur, 1), r(precio(Z1AG, 3, 10, 0.7).beneficio_med_keur, 1),
                 r(precio(Z1AG, 3, 10, 0.7).precio_fiabilidad_keur, 1), r(precio(Z1AG, 3, 10, 0.7, True).precio_fiabilidad_keur, 1),
                 r(precio(Z1AG, 3, 10, 0.9, True).beneficio_med_keur, 1), r(precio(Z1, 3, 10, 0.9).beneficio_med_keur, 1)])
    add("5.5-2034", "§5.5", "by 2034 the DSO share with the\nbattery is back to {}", lambda: [r(M(Z1AG, 2034, True))])
    add("5.5-tab-P", "§5.5 Tabla 6", "$P(\\text{{cover}})$, 2031 / 2032 / 2033 & {} & {} & {}",
        lambda: [" / ".join(r(P(c, t, b)) for t in (2031, 2032, 2033)) for c, b in ((Z1AG, False), (Z1AG, True), (Z1, False))])
    add("5.5-tab-m", "§5.5 Tabla 6", "Median $m_t$, 2031 / 2032 / 2033 & {} & {} & {}",
        lambda: [" / ".join(r(M(c, t, b)) for t in (2031, 2032, 2033)) for c, b in ((Z1AG, False), (Z1AG, True), (Z1, False))])
    add("5.5-tab-anios", "§5.5 Tabla 6", "Years of deferral, $p_{{\\min}}=0.70$ / 0.90 & {} & {} & {}",
        lambda: [f"{int(curva(c, b)[0])} / {int(curva(c, b)[4])}" for c, b in ((Z1AG, False), (Z1AG, True), (Z1, False))])
    add("5.5-tab-plan", "§5.5 Tabla 6", "Best plan (\\keur), $P_{{\\mathrm{{joint}}}}\\geq0.7$ / 0.9 & {} & {} & {}",
        lambda: [f"{r(precio(c, 3, 10, 0.7, b).beneficio_med_keur, 1)} / {r(precio(c, 3, 10, 0.9, b).beneficio_med_keur, 1)}"
                 for c, b in ((Z1AG, False), (Z1AG, True), (Z1, False))])
    add("5.5-tab-precio", "§5.5 Tabla 6", "Price of reliability (\\keur), 0.7 / 0.9 & {} & {} & {}",
        lambda: [f"{r(precio(c, 3, 10, 0.7, b).precio_fiabilidad_keur, 1)} / {r(precio(c, 3, 10, 0.9, b).precio_fiabilidad_keur, 1)}"
                 for c, b in ((Z1AG, False), (Z1AG, True), (Z1, False))])

    # §5.6 zona 2
    add("5.6-nec", "§5.6", "the need appears in 2031 in {}\\% of the draws and in 2032 in {}\\%",
        lambda: (lambda s: [pct(1 - s[2031]), pct(1 - s[2032])])(sin_nec(Z2)))
    add("5.6-T0", "§5.6", "until {} for any $p_{{\\min}}\\geq0.6$", lambda: [str(int(curva(Z2, col="T0")[0]))])
    add("5.6-ventana", "§5.6", "The year-specific window is {}\\,h in 2031--2032, grows to\n{}\\,h in 2033",
        lambda: [str(int(ventana(Z2).horas[2031])) if ventana(Z2).horas[2031] == ventana(Z2).horas[2032] else "DISTINTA", str(int(ventana(Z2).horas[2033]))])
    add("5.6-ventana37", "§5.6", "and reaches {}\\,h in 2037", lambda: [str(int(ventana(Z2).horas[2037]))])
    add("5.6-P", "§5.6", "The market covers 2031 with probability {}, 2032 with {} and 2033 with {}",
        lambda: [r(P(Z2, t)) for t in (2031, 2032, 2033)])
    add("5.6-curva", "§5.6", "The deferral is therefore two years for $p_{{\\min}}\\leq0.75$ and one above {}",
        lambda: ["(Fig.~\\ref{fig:curve}b)" if guion(curva(Z2)) == "2/2/1/1/1/1" else "CURVA " + guion(curva(Z2))])
    add("5.6-m", "§5.6", "the DSO keeps\n{}\\% of the deferral value",
        lambda: (lambda m: [rango(min(m), max(m), lambda x: pct(x))])(curva(Z2, col="m_van_med")))
    add("5.6-bat", "§5.6", "it enters the portfolio in {}\\% of the draws in 2032--2034, coverage in 2032 rises to {} and the two-year\ndeferral holds up to $p_{{\\min}}={}$",
        lambda: [rango(min(resumen(Z2, t, True, "p_bat_en_cartera") for t in (2032, 2033, 2034)),
                       max(resumen(Z2, t, True, "p_bat_en_cartera") for t in (2032, 2033, 2034)), lambda x: pct(x)),
                 r(P(Z2, 2032, True)), r(max(p for p, v in zip(PS, curva(Z2, True)) if v >= 2))])
    add("5.6-precio", "§5.6", "the unconstrained plan is\nworth \\SI{{{}}}{{\\keur}} but covers every year with probability {}; a joint reliability of 0.5--0.7 leaves\n\\SI{{{}}}{{\\keur}}, and 0.8 or more leaves \\SI{{{}}}{{\\keur}}, a price of reliability of {}\\%. With the battery the\nplan is worth \\SI{{{}}}{{\\keur}} up to a joint reliability of 0.9",
        lambda: [r(precio(Z2, 3, 10, 0.0).beneficio_med_keur, 1), r(precio(Z2, 3, 10, 0.0).p_conjunta_T),
                 r(precio(Z2, 3, 10, 0.7).beneficio_med_keur, 1), r(precio(Z2, 3, 10, 0.9).beneficio_med_keur, 1),
                 pct(precio(Z2, 3, 10, 0.9).precio_fiabilidad_keur / precio(Z2, 3, 10, 0.0).beneficio_med_keur),
                 r(precio(Z2, 3, 10, 0.9, True).beneficio_med_keur, 1)])
    add("5.6-fija", "§5.6", "under the strict criterion coverage is {} in 2031 and {} in 2032, and there is no deferral",
        lambda: [r(P(Z2FIJA, 2031, col="cubre_estricto")) if max(curva(Z2FIJA) + curva(Z2FIJA, True)) == 0 else "HAY-APLAZAMIENTO",
                 r(P(Z2FIJA, 2032, col="cubre_estricto"))])
    vf = lambda: pd.read_csv(OUT / "vf_zonas.csv")
    add("5.6-F", "§5.6", "firm downstream\nflexibility ({}\\,MW and {}\\,MW)",
        lambda: (lambda v: [rango(v[v.zona == "z1"].F_mw.min(), v[v.zona == "z1"].F_mw.max()),
                            rango(v[(v.zona == "z2") & (v.V_mw > 1e-6)].F_mw.min(), v[(v.zona == "z2") & (v.V_mw > 1e-6)].F_mw.max())])(vf()))
    add("5.6-VF", "§5.6", "({} at {} and {} at {} in zone~1; {} at {} in zone~2)",
        lambda: (lambda v: [r(P(Z1, 2034)), r(float(v[(v.zona == "z1") & (v.anio == 2034)].V_F.iloc[0])), r(P(Z1, 2035)),
                            r(float(v[(v.zona == "z1") & (v.anio == 2035)].V_F.iloc[0])), r(P(Z2, 2033)),
                            r(float(v[(v.zona == "z2") & (v.anio == 2033)].V_F.iloc[0]))])(vf()))
    add("5.6-VF036", "§5.6", "at $V_t/F_t=0.36$ zone~2 is covered with probability {} against {} for zone~1",
        lambda: [r(P(Z2, 2032)), r(P(Z1, 2031))])
    add("5.6-VF12", "§5.6", "and at 1.2 with {} against {}", lambda: [r(P(Z2, 2034)), r(P(Z1, 2037))])
    def pend(z):
        v = vf()
        v = v[(v.zona == z) & (v.V_F > 1e-3)]
        return float(np.polyfit(v.anio, v.V_F, 1)[0])
    add("5.6-pend", "§5.6", "Zone~1 gains {} per year and needs four years to go from 0.36 to 0.79; zone~2 gains {} per\nyear",
        lambda: [r(pend("z1"), 3), r(pend("z2"), 3)])
    add("1-35", "Resumen", "where the need grows {} times faster relative to firm flexibility", lambda: [r(pend("z2") / pend("z1"), 1)])

    # §3.3 / §5.4: equilibrio de referencia (a2_equilibrio_referencia.py)
    def eq():
        e = pd.read_csv(OUT / "rev_equilibrio_referencia.csv")
        x = e[e.N > e.K]
        d = 100 * (x.m_reducida_PAB - x.m_eq_PAB)
        return e, x, d
    add("3.3-psi", "§3.3", "the equilibrium implies $\\psi\\approx1.7$ (median {}), above",
        lambda: (lambda e, x, d: [rango(x.psi_implicito_mediana.min(), x.psi_implicito_mediana.max())])(*eq()))
    add("3.3-sobre", "§3.3", "the reduced form overstates the DSO share by {} points",
        lambda: (lambda e, x, d: [rango(d.min(), d.max(), lambda v: r(v, 1))])(*eq()))
    add("5.4-sobre", "§5.4", "they overstate $m$ by {} points",
        lambda: (lambda e, x, d: [rango(d.min(), d.max(), lambda v: r(v, 1))])(*eq()))

    # §6 plataforma
    def neta():
        x = pd.read_csv(OUT / f"{Z1}_regla.csv")
        x = x[(x.regla == PAB) & (x.criterio == "marginal") & (~x.con_bateria) & (x.cobertura == "estricta")].iloc[0]
        return x
    add("6-plataforma", "§6", "value \\SI{{{}}}{{\\keur}}), the DSO's net share of the value is ${}$ with one zone, {} with two,\n{} with three and {} with ten zones",
        lambda: (lambda x: [r(x.valor_keur, 1), r(x.m_neta_1z).replace("-", "-"), r(x.m_neta_2z), r(x.m_neta_3z), r(x.m_neta_10z)])(neta()))
    return C


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tex", default="paper/articulo2", help="carpeta con los .tex del manuscrito")
    a = ap.parse_args()
    texs = sorted(Path(a.tex).glob("*.tex")) if Path(a.tex).exists() else []
    texto = re.sub(r"\s+", " ", " ".join(f.read_text(encoding="utf-8") for f in texs))
    print(f"Texto: {len(texs)} ficheros .tex en {a.tex}" if texs else f"Sin .tex en {a.tex}: solo se recalculan las cifras")
    filas = []
    for i, sec, plantilla, f in comprobaciones():
        try:
            vals = f()
            esperado = re.sub(r"\s+", " ", plantilla.format(*vals))
            estado = ("OK" if esperado in texto else "DIFF") if texs else "SINTEX"
        except Exception as e:                                         # un fichero que falta no para el resto
            vals, esperado, estado = [], f"{type(e).__name__}: {e}", "ERROR"
        filas.append({"id": i, "seccion": sec, "estado": estado, "valores": " | ".join(map(str, vals)), "esperado": esperado})
    df = pd.DataFrame(filas)
    df.to_csv(OUT / "coherencia_art2.csv", index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 140)
    print(df.estado.value_counts().to_string())
    malos = df[df.estado != "OK"]
    if len(malos):
        print("\nComprobaciones que no cuadran (el texto debería contener «esperado»):")
        for _, x in malos.iterrows():
            print(f"\n[{x.estado}] {x.id} ({x.seccion})\n  valores:  {x.valores}\n  esperado: {x.esperado}")
    print(f"\nEscrito {OUT / 'coherencia_art2.csv'}")


if __name__ == "__main__":
    main()
