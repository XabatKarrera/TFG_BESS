"""Artículo 2 · revisión EPSR (2.ª ronda): trayectoria v2 (paquete P1).

Sobre a2_trayectoria.py (no lo modifica; reutiliza sus funciones) añade:
  R1-M1  entrega aleatoria DENTRO del Monte Carlo: en cada evento (horas seguidas con necesidad) cada bloque
         adjudicado entrega una fracción aleatoria: C&I todo o nada (Bernoulli f), residencial y VE agregados
         Beta (media f, cv 0,15), batería disponible con prob. a_bat y solo para eventos ≤ dur_bat horas;
         correlación ρ por cópula gaussiana. El año se cubre si se entrega la necesidad de TODOS sus eventos.
         Los eventos con horas fuera de la ventana no los puede cubrir el mercado (cobertura «estricta»).
  R1-M2  --necesidad ac: V(t, h) de results/articulo2/necesidad_ac_trayectoria.csv (a2_necesidad_ac.py).
  R1-M4  incertidumbre de la demanda: ε ~ U(−δ, δ) por sorteo sobre el INCREMENTO de carga respecto a 2025;
         IC bootstrap de P(cubre) y de la mediana de m; --semilla para la prueba de semillas.
  R2-M1  --theta 1 (reserva publicada) o 0.667 (cota con reserva secreta); por defecto U(0, 1) como antes.
  R3-M4  --techo-practico €/MWh: la reserva no pasa de ese precio de disponibilidad × volumen × 198 h.
  B1/C9  una sola reserva: R(t) de reserva_van.csv en todos los años (también 2030).
  --sobrecompra k: la distribuidora compra k·V firmes (k = 1 reproduce el artículo).
  R2-M2  --lambda-reserva λ: la distribuidora publica λ·R(t) como reserva (λ < 1: reserva por debajo de su valor).
  R2-M4  --bat-estrategica: la batería puja justo por debajo del coste de cubrir con la demanda (limit pricing)
         cuando esta cubre; si no, sigue la regla del pivotal. --contrato-anios Lc: el tercero recupera la
         inversión en Lc años (contrato plurianual sin renovación) con --valor-residual v (fracción de la
         inversión recuperable al final) y --vida-bat (años de vida con los que está hecha la curva de oferta).
  m se mide SIEMPRE frente a R(t) (valor del aplazamiento), aunque la reserva publicada sea menor.
Regla de decisión (se calcula al final, como a2_regla_decision.py, con la cobertura YA con entrega):
  marginal: T* = último año con P(cubre) ≥ p_min en todos los años desde 2029 (la del artículo);
  conjunta: T* = último año con P(cubrir TODOS los años 2029…T) ≥ p_min (más prudente).
Salidas (sufijo según opciones):
  results/articulo2/tray2{suf}_sorteos.csv · tray2{suf}_resumen.csv · tray2{suf}_regla.csv
Medio (de minutos a ~1 h con 400 sorteos y 100 simulaciones de entrega por sorteo; mejor de noche). Prueba:
  nice -n 19 python scripts/articulo2/a2_trayectoria_v2.py --n 20 --sims 20 --anios 2030-2031
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta as BETA, norm

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_curva_oferta_bateria as CB  # noqa: E402
import a2_montecarlo as MC  # noqa: E402
import a2_subasta as S  # noqa: E402
import a2_trayectoria as T  # noqa: E402

OUT = Path("results/articulo2")
NEC_AC = OUT / "necesidad_ac_trayectoria.csv"
ZONA = "z1"                                   # z2: a2_zona2.py
R_TASA, ANIO_BASE, A0 = 0.0658, 2026, 2029
OPEX, TIC, VIDA_TIC = 14.5, 265.0, 10
CV_AGREGADO = 0.15


def ventana_adaptable(Vup: np.ndarray, idx: pd.DatetimeIndex) -> np.ndarray:
    """Meses × horas del día (× laborables) que contienen todas las horas con necesidad de la previsión alta."""
    h = Vup > 1e-9
    if not h.any():
        return np.zeros(len(Vup), dtype=bool)
    lab = np.asarray(idx.dayofweek < 5)
    w = np.asarray(idx.month.isin(sorted(set(idx.month[h]))) & idx.hour.isin(sorted(set(idx.hour[h]))))
    if not (h & ~lab).any():
        w &= lab
    return w


# ---------------------------------------------------------------- necesidad horaria por año
def necesidad_horaria(modo: str, limite: float, anios: list[int]):
    """Devuelve {t: (V_h central, L_h, L2025_h)} con 8760 valores; V en MW."""
    if ZONA == "z2":
        import a2_zona2 as Z2
        return Z2.necesidad_horaria(modo, limite, anios)
    dz = pd.read_csv(CB.A.DESIGN)
    bus = int(dz.loc[dz.installed == 1, "bus"].iloc[0])
    _, s, _, _, W = CB.necesidad(bus, limite)
    series = T.buscar_series()
    acx = pd.read_parquet(CB.AC)[("sin_bess", "max_line_loading_pct")].to_numpy(float)
    K = float(acx.max() / T.interp(series, 2030).to_numpy().max())
    L25 = K * series[2025].to_numpy().max(axis=1)
    ac = pd.read_csv(NEC_AC) if modo == "ac" else None
    out = {}
    for t in anios:
        L = K * T.interp(series, t).to_numpy().max(axis=1)
        Vlin = np.clip((L - limite) / s, 0, None)
        if modo == "ac":
            a = ac[ac.anio == t]
            if a.empty:
                sys.exit(f"No hay necesidad AC de {t} en {NEC_AC}: ejecuta antes a2_necesidad_ac.py")
            V = np.zeros(8760)
            V[a.hora.to_numpy()] = a.V_ac.to_numpy()
            pos = a.V_lin > 1e-6
            ratio = float((a.V_ac[pos] / a.V_lin[pos]).median()) if pos.any() else 1.0
        else:
            V, ratio = Vlin, 1.0
        out[t] = {"V": V, "L": L, "s": s, "ratio_ac": ratio}
    return out, L25, W


def perturbar(nh: dict, L25: np.ndarray, eps: float, limite: float) -> np.ndarray:
    """Necesidad horaria con el incremento de carga escalado por (1 + ε)."""
    if abs(eps) < 1e-12:
        return nh["V"]
    Lp = L25 + (nh["L"] - L25) * (1 + eps)
    Vlin_p = np.clip((Lp - limite) / nh["s"], 0, None)
    Vlin_0 = np.clip((nh["L"] - limite) / nh["s"], 0, None)
    V = np.where(Vlin_0 > 1e-9, nh["V"] * Vlin_p / np.where(Vlin_0 > 1e-9, Vlin_0, 1), Vlin_p * nh["ratio_ac"])
    return V


def eventos(V: np.ndarray, W: np.ndarray):
    """Horas seguidas con V > 0: lista de (necesidad máx. MW, duración h, alguna hora fuera de la ventana)."""
    on = np.concatenate(([False], V > 1e-9, [False]))
    ini = np.flatnonzero(~on[:-1] & on[1:])
    fin = np.flatnonzero(on[:-1] & ~on[1:])
    return [(float(V[i:j].max()), int(j - i), bool((~W[i:j]).any())) for i, j in zip(ini, fin)]


# ---------------------------------------------------------------- entrega aleatoria
def uniformes(of: list[S.Oferta], ev, rho: float, sims: int, rng: np.random.Generator):
    """Números aleatorios comunes (sims × eventos dentro de la ventana × ofertas) para comparar carteras."""
    E = sum(1 for e in ev if not e[2])
    z = (np.sqrt(rho) * rng.standard_normal((sims, E, 1)) +
         np.sqrt(1 - rho) * rng.standard_normal((sims, E, len(of))))
    return norm.cdf(z)


def x_oferta(o: S.Oferta, U: np.ndarray, j: int, dur: np.ndarray, a_bat: float, dur_bat: int) -> np.ndarray:
    """Fracción entregada por la oferta j en cada simulación y evento (se calcula una vez y se reutiliza)."""
    u = U[:, :, j]
    if o.tipo == "BAT":
        return (u < a_bat).astype(float) * (dur <= dur_bat)[None, :]
    if o.tipo == "CI":
        return (u < o.fiabilidad).astype(float)
    f = min(o.fiabilidad, 0.999)                                  # RES, VE: fracción Beta con media f
    al = f * (1 / (CV_AGREGADO ** 2 * f / (1 - f)) - 1)
    return BETA.ppf(u, al, al * (1 - f) / f)


def p_entrega(of: list[S.Oferta], acc: dict, ev, U: np.ndarray, a_bat: float, dur_bat: int,
              cache: dict | None = None) -> tuple[float, float]:
    """(P de entregar en TODOS los eventos del año, P de fallar como mucho UN evento) con la cartera acc."""
    ev_dentro = [e for e in ev if not e[2]]
    if not ev_dentro:
        return 1.0, 1.0
    need = np.array([e[0] for e in ev_dentro])
    dur = np.array([e[1] for e in ev_dentro])
    cache = {} if cache is None else cache
    ent = np.zeros(U.shape[:2])
    for j, o in enumerate(of):
        fr = acc.get(o.id, 0.0)
        if fr <= 1e-9:
            continue
        if j not in cache:
            cache[j] = x_oferta(o, U, j, dur, a_bat, dur_bat)
        ent += fr * o.q_mw * cache[j]
    fallos = (ent < need[None, :] - 1e-9).sum(axis=1)
    return float((fallos == 0).mean()), float((fallos <= 1).mean())


def pago(of: list[S.Oferta], acc: dict, V: float, regla: str) -> float:
    by = {o.id: o for o in of}
    acc = {i: x for i, x in acc.items() if x > 1e-9}
    if regla == "pay_as_bid":
        return sum(x * by[i].q_mw * by[i].oferta_keur_mw for i, x in acc.items())
    pm = max(S.precio_firme(by[i], V) for i in acc)
    return sum(x * S.util(by[i], V) * pm for i, x in acc.items())


def _procurar1(of, V, techo, regla, ev, U, a_bat, dur_bat, objetivo):
    """Cierre de mínimo coste y, si no llega al objetivo de entrega, añade ofertas por orden de mérito
    (completando primero las aceptadas en parte) hasta llegar; si el pago pasa del techo, no se cubre."""
    sol = S.cierre(of, V, techo / V)
    if sol is None:
        return False, np.nan, np.nan, np.nan, 0, False
    acc = dict(sol["acept"])
    cache: dict = {}
    pe, pt = p_entrega(of, acc, ev, U, a_bat, dur_bat, cache)
    extra = 0
    if pe < objetivo:
        elig = sorted([o for o in of if S.precio_firme(o, V) <= techo / V * (1 + 1e-9)],
                      key=lambda o: S.precio_firme(o, V))
        for o in elig:
            if acc.get(o.id, 0.0) >= 1 - 1e-9:
                continue
            acc[o.id] = 1.0
            extra += 1
            pe, pt = p_entrega(of, acc, ev, U, a_bat, dur_bat, cache)
            if pe >= objetivo:
                break
    pg = pago(of, acc, V, regla)
    bat = any(acc.get(o.id, 0) > 1e-9 and o.tipo == "BAT" for o in of)
    if pg > techo * (1 + 1e-9):
        return False, np.nan, pe, pt, extra, bat
    return True, pg, pe, pt, extra, bat


DOS_CARTERAS = False


def procurar(of, V, techo, regla, ev, U, a_bat, dur_bat, objetivo):
    """Con --dos-carteras compara la cartera con batería y sin ella (la batería va al final de of, así que
    los números aleatorios comunes de las demás ofertas no cambian) y se queda con la que cumple el objetivo
    de entrega al menor pago; si ninguna lo cumple, con la de mayor P(entrega)."""
    r1 = _procurar1(of, V, techo, regla, ev, U, a_bat, dur_bat, objetivo)
    if not DOS_CARTERAS or not any(o.tipo == "BAT" for o in of):
        return r1
    r0 = _procurar1([o for o in of if o.tipo != "BAT"], V, techo, regla, ev, U, a_bat, dur_bat, objetivo)

    def clave(r):
        ok, pg, pe = r[0], r[1], r[2]
        cumple = bool(ok) and pe == pe and pe >= objetivo
        return (cumple, bool(ok), -pg if cumple else (pe if pe == pe else -1.0))
    return max([r0, r1], key=clave)


def bateria2(d: MC.Datos, tasa: float, captura: float, q: float, mult: float) -> S.Oferta:
    """Como a2_trayectoria.bateria, pero el coste (no el arbitraje) se multiplica por mult (contrato corto)."""
    b = d.bat
    t = b.tasa_tercero.to_numpy()

    def ext(y):
        y = y.to_numpy()
        return float(np.interp(tasa, t, y)) if tasa <= t[-1] else float(y[-1] + (y[-1] - y[-2]) / (t[-1] - t[-2]) * (tasa - t[-1]))
    r = b.iloc[int(np.abs(t - tasa).argmin())]
    q1 = float(r.compromiso_mw)
    coste = ext(b.C_fijo_keur) + ext(b.C_var_keur) / q1 * q
    arb = (captura * r.ingreso_arb_keur - r.degradacion_keur) / q1 * q
    tot = mult * coste - arb
    return S.Oferta("BAT_tercero", "BAT", q, tot / q, tot / q, 1.0, False)


def mult_contrato(tasa: float, Lc: int | None, vida: int, v_res: float) -> float:
    if not Lc:
        return 1.0
    crf = lambda n: tasa * (1 + tasa) ** n / ((1 + tasa) ** n - 1)
    return crf(Lc) * (1 - v_res * (1 + tasa) ** -Lc) / crf(vida)


def adjudicados(of: list[S.Oferta], V: float, techo: float):
    sol = S.cierre(of, V, techo / V)
    if sol is None:
        return []
    by = {o.id: o for o in of}
    return [(by[i], a) for i, a in sol["acept"].items() if a > 1e-9]


# ---------------------------------------------------------------- regla de decisión
def regla(L: pd.DataFrame, R: pd.Series, p_min: float, col: str) -> pd.DataFrame:
    df = pd.Series((1 + R_TASA) ** -(R.index - ANIO_BASE).astype(float), index=R.index)
    plat = OPEX + TIC * R_TASA / (1 - (1 + R_TASA) ** -VIDA_TIC)
    filas = []
    for (bat, rg), g in L.groupby(["con_bateria", "regla"]):
        cub = g.pivot(index="sorteo", columns="anio", values=col).astype(bool)
        pago = g.pivot(index="sorteo", columns="anio", values="pago_keur").astype(float).fillna(0.0)
        anios = cub.columns
        post = (g.pivot(index="sorteo", columns="anio", values="V_mw").fillna(0.0) > 1e-6).cummax(axis=1)
        T_marg = anios[(cub.mean() >= p_min).cumprod().astype(bool).values].max() \
            if (cub.mean() >= p_min).iloc[0] else A0 - 1
        conj = cub.cumprod(axis=1).mean()
        T_conj = anios[(conj >= p_min).values].max() if (conj >= p_min).any() else A0 - 1
        for defin, Tp in (("marginal", T_marg), ("conjunta", T_conj)):
            plan = anios[anios <= Tp]
            valor = float((R[plan] * df[plan]).sum()) if len(plan) else np.nan
            res = []
            for i in cub.index:
                c = cub.loc[i].values
                n = int(np.argmin(c)) if not c.all() else len(c)
                yrs = anios[:n][anios[:n] <= Tp]
                ok = post.loc[i, yrs].to_numpy(float)          # solo años desde la primera necesidad
                ahorro = float(((R[yrs] - pago.loc[i, yrs]) * df[yrs] * ok).sum())
                vi = float((R[plan] * df[plan] * post.loc[i, plan].to_numpy(float)).sum()) if len(plan) else np.nan
                res.append((len(yrs), ahorro, float((plat * df[yrs] * ok).sum()), vi))
            r = pd.DataFrame(res, columns=["anios", "ahorro", "cplat", "valor_i"])
            m = (r.ahorro / r.valor_i).where(r.valor_i > 0)
            fila = {"con_bateria": bat, "regla": rg, "criterio": defin, "T_plan": int(Tp),
                    "refuerzo_en": int(Tp) + 1, "valor_keur": valor, "p_falla_antes": float((r.anios < len(plan)).mean()),
                    "m_van_med": m.median(), "m_van_p05": m.quantile(0.05)}
            for nz in (1, 2, 3, 10):
                fila[f"m_neta_{nz}z"] = ((r.ahorro - r.cplat / nz) / valor).median() if valor else np.nan
            filas.append(fila)
    return pd.DataFrame(filas)


def bootstrap(x: np.ndarray, f, B: int = 1000, seed: int = 0) -> tuple[float, float]:
    x = x[~np.isnan(x)]
    if len(x) < 5:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    v = [f(x[rng.integers(0, len(x), len(x))]) for _ in range(B)]
    return float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))


# ---------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--sims", type=int, default=100, help="simulaciones de entrega por sorteo")
    ap.add_argument("--anios", default="2029-2037")
    ap.add_argument("--dos-carteras", action="store_true", help="compara cartera con y sin batería (sufijo _2c)")
    ap.add_argument("--ventana-adaptable", action="store_true",
                    help="la ventana de cada año cubre la necesidad de la previsión alta (sufijo _va)")
    ap.add_argument("--ventana-eps", type=float, default=1.0,
                    help="Fase 8: la ventana se construye con ε = F·δ (1 = +δ; 0 = previsión central; sufijo _vw)")
    ap.add_argument("--escala-costes", choices=["srad", "ninguno", "todos"], default="srad",
                    help="Fase 8: qué costes escalan con H_t/198 (ninguno → _cn; todos → _ct)")
    ap.add_argument("--ventana-horizonte", action="store_true",
                    help="zona 2: ventana base antigua (unión sobre el horizonte); sin ella, estándar (sufijo _ws)")
    ap.add_argument("--zona", choices=["z1", "z2"], default="z1", help="z2: alimentador 2, variante repartida")
    ap.add_argument("--necesidad", choices=["lineal", "ac"], default="lineal")
    ap.add_argument("--limite", type=float, default=80.0)
    ap.add_argument("--theta", default="u", help="u = U(0,1) · 1 = reserva publicada · 0.667 = cota reserva secreta")
    ap.add_argument("--sin-entrega", action="store_true", help="como el artículo: firme esperado, sin sortear la entrega")
    ap.add_argument("--rho-max", type=float, default=0.3)
    ap.add_argument("--a-bat", default="0.95,0.99", help="disponibilidad de la batería ~ U(a, b) [COMPROBAR fuente]")
    ap.add_argument("--dur-bat", type=int, default=2)
    ap.add_argument("--delta", type=float, default=0.2, help="ε ~ U(−δ, δ) sobre el incremento de carga; 0 = determinista")
    ap.add_argument("--sobrecompra", type=float, default=1.0)
    ap.add_argument("--techo-practico", type=float, default=None, help="€/MWh de disponibilidad (p. ej. 300)")
    ap.add_argument("--p-min", type=float, default=0.9)
    ap.add_argument("--objetivo-entrega", type=float, default=0.95,
                    help="la distribuidora diversifica la cartera hasta P(entrega en el año) ≥ este valor; 0 = no")
    ap.add_argument("--lambda-reserva", type=float, default=1.0)
    ap.add_argument("--psi", default=None, help="rango de ψ, p. ej. 1,2 (equilibrio de referencia: ψ ≈ 1,7)")
    ap.add_argument("--bat-estrategica", action="store_true")
    ap.add_argument("--contrato-anios", type=int, default=None)
    ap.add_argument("--valor-residual", type=float, default=0.0)
    ap.add_argument("--vida-bat", type=int, default=15, help="[COMPROBAR] vida con la que se hizo la curva de oferta")
    ap.add_argument("--semilla", type=int, default=MC.SEMILLA)
    ap.add_argument("--agrupar", default="")
    ap.add_argument("--un-agregador", action="store_true")
    a = ap.parse_args()

    anios = list(range(int(a.anios.split("-")[0]), int(a.anios.split("-")[1]) + 1))
    if a.limite != CB.LIMITE_PCT:
        CB.LIMITE_PCT = a.limite
    if a.agrupar:
        MC.AGRUPAR = frozenset(x.strip().upper() for x in a.agrupar.split(","))
        MC.UN_AGREGADOR = a.un_agregador
    global ZONA, DOS_CARTERAS
    ZONA = a.zona
    DOS_CARTERAS = a.dos_carteras
    if a.zona == "z2":
        import a2_zona2 as Z2
        T.PROV_2030, T.PROV_2050, T.RESERVA = Z2.PROV_Z2[2030], Z2.PROV_Z2[2050], Z2.RESERVA_Z2
    suf = (("_z2" if a.zona == "z2" else "") + ("_2c" if a.dos_carteras else "") + ("_va" if a.ventana_adaptable else "") + ("_ws" if a.zona == "z2" and not a.ventana_horizonte else "") + (f"_vw{a.ventana_eps:g}" if a.ventana_eps != 1 else "") + {"srad": "", "ninguno": "_cn", "todos": "_ct"}[a.escala_costes] + f"_{a.necesidad}" + ("" if a.theta == "u" else f"_th{a.theta}") + ("_sinent" if a.sin_entrega else "")
           + (f"_d{a.delta:g}" if a.delta != 0.2 else "") + (f"_k{a.sobrecompra:g}" if a.sobrecompra != 1 else "")
           + (f"_tp{a.techo_practico:g}" if a.techo_practico else "") + (f"_lim{a.limite:g}" if a.limite != 80 else "")
           + (("_agr" + "".join(sorted(MC.AGRUPAR)).lower() + ("_uno" if MC.UN_AGREGADOR else "")) if a.agrupar else "")
           + (f"_s{a.semilla}" if a.semilla != MC.SEMILLA else "")
           + (f"_psi{a.psi.replace(',', '-')}" if a.psi else "")
           + (f"_lam{a.lambda_reserva:g}" if a.lambda_reserva != 1 else "") + ("_batestr" if a.bat_estrategica else "")
           + (f"_c{a.contrato_anios}v{a.valor_residual:g}" if a.contrato_anios else "")
           + (f"_obj{a.objetivo_entrega:g}" if a.objetivo_entrega != 0.95 else "")
           + (f"_n{a.n}" if a.n != 400 else "") + (f"_dur{a.dur_bat}" if a.dur_bat != 2 else "")
           + (f"_abat{a.a_bat.replace(',', '-')}" if a.a_bat != "0.95,0.99" else "")
           + (f"_rho{a.rho_max:g}" if a.rho_max != 0.3 else ""))
    print(f"Opciones → sufijo tray2{suf}")

    nh, L25, W = necesidad_horaria(a.necesidad, a.limite, anios)
    IDX = pd.DatetimeIndex(pd.read_parquet(CB.AC).index)
    if len(IDX) != len(W):
        sys.exit(f"Calendario: {len(IDX)} horas frente a {len(W)} de la ventana")
    if a.zona == "z2" and not a.ventana_horizonte:
        W = CB.ventana(IDX)
        print(f"  zona 2: ventana base estándar, {int(W.sum())} h")
    ventanas = []
    Rser = pd.read_csv(T.RESERVA).set_index("anio").reserva_keur
    d = MC.Datos()
    if a.psi:
        MC.RANGOS["psi"] = tuple(float(x) for x in a.psi.split(","))
    rng = np.random.default_rng(a.semilla)
    P = MC.sortear(rng, a.n)
    if a.theta != "u":
        P["theta"] = float(a.theta)
    P["eps"] = rng.uniform(-a.delta, a.delta, a.n) if a.delta > 0 else 0.0
    ab = [float(x) for x in a.a_bat.split(",")]
    P["a_bat"] = rng.uniform(ab[0], ab[-1], a.n)
    P["rho"] = rng.uniform(0, a.rho_max, a.n)
    rng_e = np.random.default_rng(a.semilla + 1)
    rng_u = np.random.default_rng(a.semilla + 2)

    filas = []
    for t in anios:
        R_t = float(Rser.loc[t])
        d.pv = T.proveedores(t)
        ve = d.pv[d.pv.categoria == "ve_hogar_libre"]
        d.n_ve = float(ve.energia_anual_mwh.sum()) * 1e3 / S.KWH_ANIO_VE
        d.p_ve = float(ve.p_min_H_mw.sum())
        Wt = W
        if a.ventana_adaptable:
            Vup = perturbar(nh[t], L25, a.delta * a.ventana_eps, a.limite)
            Wt = W | ventana_adaptable(Vup, IDX)
            if a.escala_costes != "ninguno":
                MC.K_SRAD = S.SRAD_EUR_MW_H * int(Wt.sum()) / 1e3
            if a.escala_costes == "todos":
                MC.FACTOR_GILS = int(Wt.sum()) / S.HORAS_VENTANA
            vt = {"anio": t, "horas": int(Wt.sum()), "meses": " ".join(map(str, sorted(set(IDX.month[Wt])))),
                  "horas_dia": " ".join(map(str, sorted(set(IDX.hour[Wt])))),
                  "solo_laborables": bool(not (Wt & ~np.asarray(IDX.dayofweek < 5)).any()),
                  "K_SRAD_keur_mw": round(MC.K_SRAD, 3), "factor_gils": round(MC.FACTOR_GILS, 3)}
            ventanas.append(vt)
            print(f"  ventana {t}: {vt}")
        for i, p in P.iterrows():
            Vh = perturbar(nh[t], L25, p.eps, a.limite)
            V = float(Vh.max())
            if V <= 1e-6:
                for cb in (False, True):
                    for rg in ("pay_as_bid", "uniforme"):
                        filas.append((t, i, cb, rg, True, 0.0, 1.0, 1.0, True, 0.0, 0, 0, 0, p.eps, 0, False, 1.0, True))
                continue
            ev = eventos(Vh, Wt)
            n_fuera = sum(e[2] for e in ev)
            n_largos = sum(e[1] > a.dur_bat for e in ev)
            Vp = a.sobrecompra * V
            techo = a.lambda_reserva * R_t
            if a.techo_practico is not None:
                techo = min(techo, a.techo_practico * Vp * S.HORAS_VENTANA / 1e3)
            S.TECHO_KEUR = techo
            d.V, d.R, d.horas_util = Vp, techo / Vp, int((Vh > 0).sum())
            of = d.ofertas(p)
            mult = mult_contrato(p.tasa_bat, a.contrato_anios, a.vida_bat, a.valor_residual)
            bat = [bateria2(d, p.tasa_bat, p.captura, Vp, mult)]
            pago_dem = {}
            for cb in (False, True):
                base = of + (bat if cb else [])
                for rg in ("pay_as_bid", "uniforme"):
                    ofr = MC.estrategico(base, Vp, d.R, rg, p)
                    if cb and a.bat_estrategica and pago_dem.get(rg) is not None:
                        ofr = [replace(o, oferta_keur_mw=max(o.coste_keur_mw, min(d.R * S.util(o, Vp) / o.q_mw,
                                                                                    0.99 * pago_dem[rg] / o.q_mw)))
                               if o.tipo == "BAT" else o for o in ofr]
                    if a.sin_entrega:
                        r = S.liquidar(ofr, Vp, techo, rg)
                        res_, pg, extra, badj = r["resuelve"], r["pago_keur"], 0, False
                        pe = pt = (1.0 if res_ else np.nan)
                    else:
                        U = uniformes(ofr, ev, p.rho, a.sims, np.random.default_rng([a.semilla, t, i]))
                        res_, pg, pe, pt, extra, badj = procurar(ofr, Vp, techo, rg, ev, U, p.a_bat, a.dur_bat,
                                                       a.objetivo_entrega)
                    r = {"resuelve": res_, "pago_keur": pg, "m": (1 - pg / R_t) if res_ else np.nan}
                    if not cb:
                        pago_dem[rg] = pg if res_ else None
                    u_ = rng_u.random()
                    cub_real = bool(res_) and (u_ < pe)
                    cub_tol = bool(res_) and (u_ < pt)                   # mismo número: cub_real ⇒ cub_tol
                    filas.append((t, i, cb, rg, r["resuelve"], r["pago_keur"], r["m"], pe, cub_real, V, len(ev),
                                  n_largos, n_fuera, p.eps, extra, badj, pt, cub_tol))
        print(f"  {t} hecho")

    cols = ["anio", "sorteo", "con_bateria", "regla", "resuelve", "pago_keur", "m", "p_entrega", "cubre", "V_mw",
            "n_eventos", "n_eventos_largos", "n_eventos_fuera", "eps", "ofertas_extra", "bat_adjudicada", "p_entrega_tol", "cubre_tol"]
    L = pd.DataFrame(filas, columns=cols)
    L["cubre_estricto"] = L.cubre & (L.n_eventos_fuera == 0)
    L["cubre_tol_estricto"] = L.cubre_tol & (L.n_eventos_fuera == 0)
    L = L.merge(P[["theta", "psi", "rho", "a_bat"]].rename_axis("sorteo").reset_index(), on="sorteo")
    OUT.mkdir(parents=True, exist_ok=True)
    L.round(5).to_csv(OUT / f"tray2{suf}_sorteos.csv", index=False)
    if ventanas:
        pd.DataFrame(ventanas).to_csv(OUT / f"ventana{suf}.csv", index=False)

    res = []
    for (t, cb, rg), g in L.groupby(["anio", "con_bateria", "regla"]):
        pc = (g.resuelve * g.p_entrega.fillna(0)).to_numpy(float)
        mc = g.m[g.resuelve].to_numpy(float)
        lo, hi = bootstrap(pc, np.mean)
        mlo, mhi = bootstrap(mc, np.median)
        res.append({"anio": t, "con_bateria": cb, "regla": rg, "V_med_mw": g.V_mw.median(),
                    "reserva_keur": float(Rser.loc[t]), "p_subasta": g.resuelve.mean(),
                    "p_cubre": pc.mean(), "p_cubre_ic95": f"{lo:.3f}–{hi:.3f}",
                    "p_cubre_estricto": g.cubre_estricto.mean(),
                    "p_cubre_tol": (g.resuelve * g.p_entrega_tol.fillna(0)).mean(), "m_mediana": np.median(mc) if len(mc) else np.nan,
                    "m_ic95": f"{mlo:.3f}–{mhi:.3f}", "m_p05": np.quantile(mc, 0.05) if len(mc) else np.nan,
                    "m_esperada_incond": float(np.nansum(g.m.where(g.cubre, 0.0)) / len(g)),
                    "eventos_med": g.n_eventos.median(), "eventos_largos_med": g.n_eventos_largos.median(),
                    "eventos_fuera_med": g.n_eventos_fuera.median(), "extra_med": g.ofertas_extra.median(),
                    "p_bat_en_cartera": g.bat_adjudicada.mean()})
    res = pd.DataFrame(res)
    res.round(4).to_csv(OUT / f"tray2{suf}_resumen.csv", index=False)

    rg_out = pd.concat([regla(L, Rser, a.p_min, "cubre").assign(cobertura="ventana_ok"),
                        regla(L, Rser, a.p_min, "cubre_estricto").assign(cobertura="estricta"),
                        regla(L, Rser, a.p_min, "cubre_tol").assign(cobertura="tolerante_1_evento")])
    rg_out.round(4).to_csv(OUT / f"tray2{suf}_regla.csv", index=False)

    pd.set_option("display.width", 220)
    print(res[["anio", "con_bateria", "regla", "V_med_mw", "p_subasta", "p_cubre", "p_cubre_ic95", "p_cubre_tol",
               "m_mediana", "m_ic95", "extra_med", "p_bat_en_cartera"]].round(3).to_string(index=False))
    print(rg_out[["cobertura", "con_bateria", "regla", "criterio", "T_plan", "p_falla_antes", "m_van_med", "m_van_p05",
                  "m_neta_2z"]].round(3).to_string(index=False))
    print(f"Escrito results/articulo2/tray2{suf}_{{sorteos,resumen,regla}}.csv")


if __name__ == "__main__":
    main()
