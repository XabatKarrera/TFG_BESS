"""B6 (revisión EPSR): trayectoria 2026–2050 — VAN de cuatro estrategias y año óptimo de aplazamiento.

Uso (raíz del repo; sin MILP, unos minutos):  python scripts/revision/b6_van.py
Salida: results/revision/B6/van.csv, disparos.csv, anual.csv y van.json.

Método (aprobado el 13-11; declarar en el texto):
- Trayectoria: carga, P y Q horarias de cada elemento interpoladas linealmente entre los diagnósticos
  sin actuar de 2025 (base), 2030 y 2050 (results/comparacion_anual/…).
- Disparo: primer año en que la carga máxima con la capacidad instalada supera el 80 %.
  Escalera de tamaños: trafos 25 → 31,5 → 50 MVA; líneas 145 A → cable nuevo (acciones.csv).
- Estrategias:
    (a) reforzar ya: todas las obras de 2050 en 2026;
    (b) por etapas: cada elemento sube un escalón en su año de disparo;
    (c) híbrido y luego refuerzo: trafos como (b); las líneas se alivian con una batería desde su
        disparo hasta el año Y en que se refuerzan; Y se elige minimizando el VAN;
    (d) híbrido con flexibilidad: trafos como (b); las líneas con flexibilidad a precio_flex hasta Y
        (flexibilidad sin tope de participación: cota del valor del aplazamiento);
    (e) como (d), con la flexibilidad limitada al potencial social (SHARE_SOCIAL de la demanda de cada
        nudo y hora; Gils 2014/2016, Hu et al. 2025): lo que se puede aplazar de verdad.
- Poda (como la repotenciación): solo se refuerzan las líneas de los acciones.csv podados; tras
  reforzar la 2-3, la carga de la 1-2 se escala por la relación AC refuerzo/sin actuar (F12).
- Batería: P y E mínimas por sequent-peak (como B1) del exceso combinado de las líneas, compradas al
  disparo para el peor año hasta Y; reposición a los 15 años. Flexibilidad: precio × MWh de exceso del año,
  con comprobación horaria de que cabe en la flexibilidad disponible.
- Δ pérdidas (como la Tabla 3): ahorro de los trafos reforzados y de las líneas reforzadas interpolado
  entre los valores AC de 2030 y 2050 de B7(c) (0 en 2025); la flexibilidad añade su reducción
  escalada con los MWh.
- VAN a 2026, tasa de costs.discount_rate, términos reales, inversión al inicio del año, valor residual
  lineal al final de 2050 (40 años red, 15 baterías).
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from bess_research.config import load_scenario
from bess_research.energia_acumulada import carga_activa_con_signo, exceso_y_margen, sequent_peak
from bess_research.network import build_network, build_profiles, bus_demand_mw

R = Path("results")
C = R / "comparacion_anual"
CFG = Path("config/scenarios")
AN = list(range(2026, 2051))
LIM = 80.0
LINEAS = ("Line 1-2", "Line 2-3", "Line 3-8")
TRAFOS = ("Trafo 0-1", "Trafo 0-12")


def yaml_de(n: str) -> Path:
    return sorted(CFG.rglob(f"{n}.yaml"))[0]


def commit() -> str:
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()


def crf(r, n):
    return r / (1 - (1 + r) ** -n)


# ---------------------------------------------------------------- datos horarios por año
def serie(carpeta: Path) -> dict[str, pd.DataFrame]:
    li, tr = pd.read_csv(carpeta / "lineas.csv"), pd.read_csv(carpeta / "trafos.csv")
    out = {}
    for n in LINEAS:
        x = li[li.nombre == n].sort_values("hora")
        out[n] = pd.DataFrame(dict(c=x.carga_pct.to_numpy(), p=x.p_from_mw.to_numpy(), q=x.q_from_mvar.to_numpy()))
    for n in TRAFOS:
        x = tr[tr.nombre == n].sort_values("hora")
        out[n] = pd.DataFrame(dict(c=x.carga_pct.to_numpy(), p=x.p_hv_mw.to_numpy(), q=x.q_hv_mvar.to_numpy()))
    return out


S = {2025: serie(C / "2030_anual" / "base"), 2030: serie(C / "2030_anual" / "sin_actuar"), 2050: serie(C / "2050_anual" / "sin_actuar")}


def interp(n: str, t: int) -> pd.DataFrame:
    a, b = (2025, 2030) if t <= 2030 else (2030, 2050)
    w = (t - a) / (b - a)
    x = S[a][n] * (1 - w) + S[b][n] * w
    if n in LINEAS and T01 is not None and t >= T01:
        x = x.assign(c=x.c * KTR)        # T0-1 ya a 31,5 MVA: misma corrección K que el Artículo 2
    return x


def exceso(n: str, t: int, k: float, lim: float = LIM) -> tuple[np.ndarray, np.ndarray]:
    x = interp(n, t)
    lp, cap, sn = carga_activa_con_signo(x.c.to_numpy() / k, x.p.to_numpy(), x.q.to_numpy(), lim)
    return exceso_y_margen(lp, cap, sn)


def carga_max(n: str, t: int, k: float) -> float:
    return float(interp(n, t).c.max() / k)


# ---------------------------------------------------------------- T0-1 reforzado en la trayectoria
# Las series sin actuar llevan el T0-1 a 25 MVA. Desde su disparo (25 -> 31,5 MVA), la carga de las
# líneas se corrige por K = máx. AC del híbrido 2030 sin batería (T0-1 a 31,5) / máx. de las series en 2030,
# la misma hipótesis que el Artículo 2 (a2_trayectoria.py).
KTR, T01 = 1.0, None
T01 = next((t for t in AN if carga_max("Trafo 0-1", t, 1.0) > LIM), None)
_AC = pd.read_parquet("results/2030/baterias_hibrido_2030_anual/ac_comparison.parquet")[("sin_bess", "max_line_loading_pct")].to_numpy(float)
KTR = float(_AC.max() / max(S[2030][n].c.max() for n in ("Line 1-2", "Line 2-3")))
assert T01 is not None and 0.95 < KTR <= 1.0, f"T01={T01}, KTR={KTR}"
print(f"T0-1 a 31,5 MVA en {T01}; corrección de las líneas K = {KTR:.4f}")


# ---------------------------------------------------------------- costes y escaleras
A30 = pd.read_csv(R / "2030" / "sin_actuar_2030_anual" / "repotenciacion" / "acciones.csv")
A50 = pd.read_csv(R / "2050" / "sin_actuar_2050_anual" / "repotenciacion" / "acciones.csv")
SC = load_scenario(yaml_de("baterias_plano_2030_anual"))
COST = SC["costs"]
RATE = float(COST["discount_rate"])
REINF = load_scenario(yaml_de("sin_actuar_2030_anual")).get("reinforcement", {})
VIDA_RED = int(REINF.get("lifetime_years", 40))
VIDA_BAT = int(COST["lifetime_years"])
ETA = float(SC["battery"]["efficiency_charge"]) * float(SC["battery"]["efficiency_discharge"])
BAT = SC["battery"]
# Los MILP apuntan al límite menos el margen de linealización: las cotas usan el mismo límite efectivo
LIM_BAT = LIM - float(load_scenario(yaml_de("baterias_hibrido_2030_anual"))["linearization"].get("loading_margin_percent", 0.0))
SCF = load_scenario(yaml_de("flex_hibrido_2050_anual_p25"))
FX = SCF["flexibility"]
LIM_FLEX = LIM - float(SCF["linearization"].get("loading_margin_percent", 0.0))
PRECIO_FLEX = float(FX["price_eur_mwh"])


def fila(df, n):
    r = df[df.nombre == n]
    return None if r.empty else r.iloc[0]


def ratio_linea(n: str) -> float:
    o = pd.read_csv(Path(load_scenario(yaml_de("sin_actuar_2030_anual"))["network"]["folder"]) / "line.csv")
    f = pd.read_csv(Path(load_scenario(yaml_de("refuerzo_2050_anual"))["network"]["folder"]) / "line.csv")
    return float(f.loc[f.name == n, "max_i_ka"].iloc[0] / o.loc[o.name == n, "max_i_ka"].iloc[0])


LINEAS = tuple(n for n in LINEAS if fila(A50, n) is not None)   # con la poda, la 3-8 no se refuerza
assert LINEAS == ("Line 1-2", "Line 2-3"), f"líneas inesperadas en acciones.csv de 2050: {LINEAS}"
PODA_12_2030 = fila(A30, "Line 1-2") is None                     # 2030: la 1-2 sobra si se refuerza la 2-3
SHARE_SOCIAL = 0.14                                               # (e): cota optimista del potencial social
SHARE_SOCIAL_CENTRAL = 0.07                                       # (e7): caso central (VE al 10 %, Hu et al. 2025)
T31 = fila(A30, "Trafo 0-1")
ESCALERA = {n: [(31.5 / 25, float(T31.capex_eur), float(T31.om_eur_year), "31,5 MVA"),
                (50 / 25, float(fila(A50, n).capex_eur), float(fila(A50, n).om_eur_year), "50 MVA")] for n in TRAFOS}
for n in LINEAS:
    r = fila(A50, n)
    ESCALERA[n] = [(ratio_linea(n), float(r.capex_eur), float(r.om_eur_year), "cable nuevo")]


def _cmax(anio: int, alt: str, n: str) -> float:
    x = pd.read_csv(C / f"{anio}_anual" / alt / "lineas.csv")
    return float(x.loc[x.nombre == n, "carga_pct"].max())


# Carga de la 1-2 con la 2-3 reforzada / sin actuar (máximos AC). En 2050 la 1-2 del refuerzo lleva
# cable nuevo: se pasa a % del cable original con ratio_linea.
F12 = {2030: _cmax(2030, "refuerzo", "Line 1-2") / _cmax(2030, "sin_actuar", "Line 1-2"),
       2050: _cmax(2050, "refuerzo", "Line 1-2") * ratio_linea("Line 1-2") / _cmax(2050, "sin_actuar", "Line 1-2")}
assert all(0.9 < v <= 1.0 for v in F12.values()), f"F12 fuera de rango: {F12}"


def f12(t: int) -> float:
    return F12[2030] if t <= 2030 else F12[2030] + (F12[2050] - F12[2030]) * (t - 2030) / 20


def disparo_12(desde: int, t23: int | None) -> int | None:
    """Primer año >= desde en que la 1-2 pasa del 80 %, escalada por f12 desde que se refuerza la 2-3."""
    ts = [t for t in AN if t >= desde
          and carga_max("Line 1-2", t, 1.0) * (f12(t) / (KTR if T01 is not None and t >= T01 else 1.0) if t23 is not None and t >= t23 else 1.0) > LIM]
    return ts[0] if ts else None


# ---------------------------------------------------------------- pérdidas (B7(c))
EV = pd.read_csv(R / "revision" / "B7" / "subconjuntos_evaluados.csv")
EVJ = json.loads((R / "revision" / "B7" / "subconjuntos_evaluados.json").read_text())


def dperd(anio: int, reforzados: str) -> float:
    r = EV[(EV.anio == anio) & (EV.reforzados == reforzados)]
    return float(r.dperdidas_red_keur.iloc[0]) * 1e3


DL_TRAFO = {2030: dperd(2030, "Trafo 0-1"), 2050: dperd(2050, "Trafo 0-1 + Trafo 0-12")}
ET30, ET50 = " + ".join(A30.nombre), " + ".join(A50.nombre)   # subconjuntos de B7(c) del refuerzo podado
def dperd_refuerzo(anio: int) -> float:
    """Δ pérdidas del refuerzo (podado) frente a sin actuar, de comparacion_anual/costes.csv (€/año)."""
    c = pd.read_csv(C / "costes.csv")
    return float(c[(c.anio == f"{anio}_anual") & (c.clave == "refuerzo")].delta_perdidas_eur_anio.iloc[0])


# B7(c) no evaluó todos los subconjuntos (poda por coste): las del refuerzo podado salen de comparacion
DL_LINEAS = {2030: dperd_refuerzo(2030) - DL_TRAFO[2030], 2050: dperd_refuerzo(2050) - DL_TRAFO[2050]}
assert abs(dperd_refuerzo(2050) - dperd(2050, ET50)) < 500, "las pérdidas del refuerzo 2050 no cuadran con B7(c)"
DL_FLEX_2050 = float(EVJ["2050_perdidas_extra_alivio_keur"]) * 1e3


def lin(d: dict, t: int) -> float:
    pts = {2025: 0.0, **d}
    a, b = (2025, 2030) if t <= 2030 else (2030, 2050)
    return pts[a] + (pts[b] - pts[a]) * (t - a) / (b - a)


# ---------------------------------------------------------------- flexibilidad disponible
def flex_disponible(share: float | None = None) -> dict[int, np.ndarray]:
    out = {}
    for anio in (2030, 2050):
        sc = load_scenario(yaml_de(f"sin_actuar_{anio}_anual"))
        net, pr = build_network(sc), build_profiles(sc)
        cands = [int(b) for b in load_scenario(yaml_de("flex_hibrido_2050_anual_p25"))["battery"]["candidate_buses"]]
        fbus = {int(b) for b in (FX.get("buses") or cands)}
        dem = bus_demand_mw(net, pr, cands, FX.get("load_categories") or None)
        f = float(FX.get("max_share_of_load", 1.0)) if share is None else share
        cap = np.minimum(float(FX["max_mw"]), f * dem)
        out[anio] = cap[:, [i for i, b in enumerate(cands) if b in fbus]].sum(axis=1)   # cota: todos aguas abajo de 1-2
    return out


# ---------------------------------------------------------------- estrategias
def va(t: int) -> float:
    return (1 + RATE) ** -(t - 2026)


RECUPERAR_BATERIA = False   # sensibilidad: la batería retirada antes de 2050 conserva su valor residual


def obra(flujos, t, capex, om, vida, etiqueta, fin=2050, recuperar=False):
    """Inversión en t, O&M de t a fin; valor residual lineal solo si sigue en servicio al final de 2050.
    Si se retira antes (fin < 2050) no se recupera nada (supuesto conservador)."""
    flujos.append((t, capex, f"{etiqueta} ({t})"))
    for u in range(t, fin + 1):
        flujos.append((u, om, None))
    if fin == 2050 or recuperar:
        flujos.append((fin, -capex * max(vida - (fin - t + 1), 0) / vida, None))


def trafos(flujos, desde_ya=False) -> int | None:
    """Trafos por etapas (o directamente al último escalón en 2026). Devuelve el primer año de obra."""
    primero = None
    for n in TRAFOS:
        if desde_ya:
            if carga_max(n, 2050, 1.0) > LIM:
                kk, cx, om, et = ESCALERA[n][-1]
                obra(flujos, 2026, cx, om, VIDA_RED, f"{n} → {et}")
                primero = 2026
            continue
        k, escal, inst = 1.0, 0, []
        for t in AN:
            while escal < len(ESCALERA[n]) and carga_max(n, t, k) > LIM:
                inst.append((t, *ESCALERA[n][escal]))
                k, escal = ESCALERA[n][escal][0], escal + 1
        for i, (t, kk, cx, om, et) in enumerate(inst):
            fin = inst[i + 1][0] - 1 if i + 1 < len(inst) else 2050
            obra(flujos, t, cx, om, VIDA_RED, f"{n} → {et}", fin)
            primero = t if primero is None else min(primero, t)
    return primero


def disparo(n: str) -> int | None:
    ts = [t for t in AN if carga_max(n, t, 1.0) > LIM]
    return ts[0] if ts else None


def disparo_lineas() -> int | None:
    ts = [disparo(n) for n in LINEAS[:2] if disparo(n) is not None]
    return min(ts) if ts else None


def lineas_refuerzo(flujos, t=None) -> None:
    """Refuerza las líneas que se sobrecargan antes de 2050: en t (si se da) o en su propio disparo.
    Con la poda, la 1-2 se refuerza cuando lo pide su carga ya escalada por la 2-3 reforzada."""
    td23 = disparo("Line 2-3")
    t23 = None if td23 is None else (2026 if t == 2026 else (td23 if t is None else max(t, 2026)))
    for n in LINEAS:
        td = disparo(n)
        if td is None:
            continue
        kk, cx, om, et = ESCALERA[n][0]
        cuando = td if t is None else max(t, 2026)
        if t == 2026:
            cuando = 2026                                   # (a): todo ya
        elif n == "Line 1-2" and PODA_12_2030:
            # (b): disparo propio antes de la 2-3, o escalado después; (c)-(e): desde Y, ya escalado
            cuando = disparo_12(2026 if t is None else max(t, 2026), t23)
            if cuando is None:
                continue
        obra(flujos, cuando, cx, om, VIDA_RED, f"{n} → {et}")


def perdidas(flujos, t_trafo, t_lineas, flex_mwh=None):
    for t in AN:
        v = (lin(DL_TRAFO, t) if t_trafo is not None and t >= t_trafo else 0.0) + \
            (lin(DL_LINEAS, t) if t_lineas is not None and t >= t_lineas else 0.0)
        if flex_mwh is not None:
            v += DL_FLEX_2050 * flex_mwh.get(t, 0.0) / FLEX_2050_MWH
        flujos.append((t, v, None))


def exceso_lineas(t: int, lim: float = LIM):
    ds, hs = zip(*(exceso(n, t, 1.0, lim) for n in LINEAS[:2]))
    return np.max(ds, axis=0), np.min(hs, axis=0)


def bateria_minima(t: int) -> tuple[float, float]:
    d, h = exceso_lineas(t, LIM_BAT)
    e, ok = sequent_peak(d, h, eta=ETA)
    if not ok:
        return float(d.max()), np.inf
    p = float(d.max())
    en = max(e / (float(BAT["soc_max"]) - float(BAT["soc_min"])), float(BAT["e_to_p_min_h"]) * p)
    return max(p, en / float(BAT["e_to_p_max_h"])), en


def coste_bateria(p, e):
    return (COST["capex_energy_eur_per_mwh"] * e + COST["capex_power_eur_per_mw"] * p
            + (COST["capex_fixed_eur_per_site"] if p > 0 else 0.0))


def van(flujos) -> float:
    return float(sum(v * va(t) for t, v, _ in flujos))


def estrategia(nombre: str, Y: int | None = None) -> tuple[float, list[str], dict]:
    f, info = [], {}
    t1 = disparo_lineas()
    if nombre == "a_reforzar_ya":
        tt = trafos(f, desde_ya=True)
        lineas_refuerzo(f, 2026)
        perdidas(f, tt, 2026)
    elif nombre == "b_por_etapas":
        tt = trafos(f)
        lineas_refuerzo(f)
        perdidas(f, tt, t1)
    elif nombre == "c_hibrido_bateria":
        tt = trafos(f)
        fin = min(Y - 1, 2050)
        sizes = [bateria_minima(t) for t in range(t1, fin + 1)]
        p, e = max(s[0] for s in sizes), max(s[1] for s in sizes)
        if not np.isfinite(e):
            return np.inf, [], dict(motivo="sin batería posible (sequent-peak)")
        cx = coste_bateria(p, e)
        for t0 in range(t1, fin + 1, VIDA_BAT):
            obra(f, t0, cx, cx * COST["om_pct_capex_year"], VIDA_BAT, f"batería {p:.2f} MW / {e:.2f} MWh",
                 min(t0 + VIDA_BAT - 1, fin), recuperar=RECUPERAR_BATERIA)
        if Y <= 2050:
            lineas_refuerzo(f, Y)
        perdidas(f, tt, Y if Y <= 2050 else None)
        info = dict(bateria_mw=round(p, 3), bateria_mwh=round(e, 3))
    elif nombre in ("d_hibrido_flex", "e_flex_social", "e_flex_social_7"):
        tt = trafos(f)
        mwh, horas_no = {}, 0
        D = {"d_hibrido_flex": DISP, "e_flex_social": DISP_S, "e_flex_social_7": DISP_S7}[nombre]
        tol = 0.1 if nombre == "d_hibrido_flex" else 0.0   # (e): sin tolerancia (sería un 20 % de la oferta)
        for t in range(t1, min(Y, 2051)):
            d, _ = exceso_lineas(t, LIM_FLEX)
            disp = D[2030] + (D[2050] - D[2030]) * max(t - 2030, 0) / 20
            horas_no += int((d > disp + tol).sum())
            mwh[t] = float(d.sum())
            f.append((t, PRECIO_FLEX * mwh[t], None))
        if horas_no:
            return np.inf, [], dict(horas_sin_flex=horas_no)
        if Y <= 2050:
            lineas_refuerzo(f, Y)
        perdidas(f, tt, Y if Y <= 2050 else None, mwh)
        info = dict(flex_mwh_2030=round(mwh.get(2030, 0.0), 1), flex_mwh_max=round(max(mwh.values(), default=0.0), 1))
    return van(f), [e for _, _, e in f if e], info


def main() -> None:
    global DISP, DISP_S, DISP_S7, FLEX_2050_MWH
    global PRECIO_FLEX, RECUPERAR_BATERIA
    out = R / "revision" / "B6"
    out.mkdir(parents=True, exist_ok=True)
    DISP = flex_disponible()
    DISP_S = flex_disponible(SHARE_SOCIAL)
    DISP_S7 = flex_disponible(SHARE_SOCIAL_CENTRAL)
    d50, _ = exceso_lineas(2050, LIM_FLEX)
    FLEX_2050_MWH = float(d50.sum())
    disparos = []
    for n in LINEAS + TRAFOS:
        for i, (k, cx, om, et) in enumerate([(1.0, 0, 0, "actual")] + ESCALERA[n]):
            ts = [t for t in AN if carga_max(n, t, k) > LIM]
            disparos.append(dict(elemento=n, capacidad=et, primer_anio_sobre_80=ts[0] if ts else None,
                                 carga_2030=round(carga_max(n, 2030, k), 1), carga_2050=round(carga_max(n, 2050, k), 1)))
    t1 = disparo_lineas()
    p30, e30 = bateria_minima(2030)
    chequeo = dict(limite_bateria=LIM_BAT, limite_flex=LIM_FLEX,
                   bateria_cota_2030=dict(mw=round(p30, 3), mwh=round(e30, 3), milp_mw=0.236, milp_mwh=0.484),
                   flex_cota_2050_mwh=round(FLEX_2050_MWH, 1), flex_milp_2050_mwh=1758.0, disparo_lineas=t1,
                   poda_12_2030=PODA_12_2030, f12={k: round(v, 4) for k, v in F12.items()},
                   share_social=SHARE_SOCIAL,
                   flex_social_pico_mw={a: round(float(v.max()), 2) for a, v in DISP_S.items()},
                   subconjuntos_perdidas=dict(a2030=ET30, a2050=ET50))
    filas = []
    for nombre in ("a_reforzar_ya", "b_por_etapas"):
        v, ev, info = estrategia(nombre)
        filas.append(dict(estrategia=nombre, Y=None, van_keur=round(v / 1e3, 1), anualidad_keur=round(v * crf(RATE, 25) / 1e3, 1),
                          eventos="; ".join(ev), **info))
    for nombre in ("c_hibrido_bateria", "d_hibrido_flex", "e_flex_social", "e_flex_social_7"):
        res = []
        for Y in range(t1 + 1, 2052):
            v, ev, info = estrategia(nombre, Y)
            res.append((v, Y, ev, info))
        v, Y, ev, info = min(res, key=lambda x: x[0])
        filas.append(dict(estrategia=nombre, Y=(Y if Y <= 2050 else "más allá de 2050"), van_keur=round(v / 1e3, 1),
                          anualidad_keur=round(v * crf(RATE, 25) / 1e3, 1) if np.isfinite(v) else np.inf,
                          eventos="; ".join(ev), **info))
        pd.DataFrame([dict(Y=y, van_keur=round(x / 1e3, 1) if np.isfinite(x) else np.inf) for x, y, _, _ in res]) \
            .to_csv(out / f"barrido_Y_{nombre}.csv", index=False)
    pd.DataFrame(disparos).to_csv(out / "disparos.csv", index=False)
    t = pd.DataFrame(filas)
    t.to_csv(out / "van.csv", index=False)
    (out / "van.json").write_text(json.dumps(dict(commit=commit(), fecha=datetime.now().isoformat(timespec="seconds"),
                                                  tasa=RATE, vida_red=VIDA_RED, vida_bat=VIDA_BAT, precio_flex=PRECIO_FLEX,
                                                  dl_trafo=DL_TRAFO, dl_lineas=DL_LINEAS, dl_flex_2050=DL_FLEX_2050,
                                                  chequeo=chequeo), indent=2, ensure_ascii=False))
    sens = []
    vb = float(t.loc[t.estrategia == "b_por_etapas", "van_keur"].iloc[0])
    base_precio = PRECIO_FLEX
    for pr in (25.0, 50.0, 75.0, 100.0, 150.0):
        PRECIO_FLEX = pr
        mejor = min(((estrategia("d_hibrido_flex", Y)[0], Y) for Y in range(t1 + 1, 2052)), key=lambda x: x[0])
        sens.append(dict(caso=f"d_flex_{pr:.0f}_eur_mwh", van_keur=round(mejor[0] / 1e3, 1), Y=mejor[1],
                         frente_a_b_keur=round(mejor[0] / 1e3 - vb, 1)))
    PRECIO_FLEX = base_precio
    RECUPERAR_BATERIA = True
    mejor = min(((estrategia("c_hibrido_bateria", Y)[0], Y) for Y in range(t1 + 1, 2052)), key=lambda x: x[0])
    sens.append(dict(caso="c_bateria_recuperada", van_keur=round(mejor[0] / 1e3, 1), Y=mejor[1],
                     frente_a_b_keur=round(mejor[0] / 1e3 - vb, 1)))
    RECUPERAR_BATERIA = False
    pd.DataFrame(sens).to_csv(out / "sensibilidad.csv", index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 200)
    print(pd.DataFrame(disparos).to_string(index=False))
    print(json.dumps(chequeo, indent=2, ensure_ascii=False))
    print(t.drop(columns=["eventos"]).to_string(index=False))
    print(pd.DataFrame(sens).to_string(index=False))


if __name__ == "__main__":
    main()
