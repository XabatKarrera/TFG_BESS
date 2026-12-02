"""Artículo 2 · Monte Carlo de la subasta de disponibilidad de 2030.

Cada sorteo toma los parámetros inciertos (rangos abajo, con su fuente), construye las ofertas, y
para N = 1…12 proveedores de demanda (de mayor a menor volumen firme), con y sin la oferta de la
batería y con las dos reglas de pago, liquida la subasta con ofertas estratégicas que dependen de la
regla (Sayfutdinov et al. 2022, Applied Energy: en pay-as-bid la estrategia dominante es sobreofertar;
en precio uniforme, retener capacidad, que aquí modela el pivotal):
    pivotal (ambas reglas)      → coste + θ·(R − coste),       θ ~ U(0, 1)
    no pivotal, pay-as-bid      → coste + ψ·(p̂ − coste),       ψ ~ U(0, 1); p̂ = precio de cierre
                                  uniforme con ofertas a coste (sobreoferta hacia el precio esperado)
    no pivotal, uniforme        → coste·(1 + μ),               μ ~ U(0, 0,10) (casi veraz)
Salidas:
    results/articulo2/mc_2030_sorteos.csv    un registro por sorteo × N × batería × regla
    results/articulo2/mc_2030_resumen.csv    mediana y percentiles 5–95 de m; P(se cubre V)
    results/articulo2/mc_2030_sensibilidad.csv  correlación de Spearman de m con cada parámetro
Reproducible: semilla fija. Ligero (≈ 30 s para 5000 sorteos). Uso desde la raíz del repo:
    nice -n 19 python scripts/articulo2/a2_montecarlo.py --n 5000
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_subasta as S  # noqa: E402

# ---------------------------------------------------------------- parámetros
SEMILLA = 2026
N_MAX = 12
SAL_SORTEOS = Path("results/articulo2/mc_2030_sorteos.csv")
SAL_RESUMEN = Path("results/articulo2/mc_2030_resumen.csv")
SAL_SENS = Path("results/articulo2/mc_2030_sensibilidad.csv")
# Extremo bajo del coste residencial (k€/MW·año). None = 2 × SRAD (16,9). Sensibilidad --coste-res-min 8.1:
# precio medio observado en NGED 2024/25 (Scheduled Availability + Operational Utilisation): £18,54/MW/h de
# disponibilidad + £1113/MWh de utilización, con 1 £ = 1,1670 € (BCE 2025), 198 h y ≈ 2,9 MWh/MW·año.
C_RES_MIN: float | None = None
FACTOR_GILS = 1.0   # Fase 8 (--escala-costes todos): escala las cotas de Gils con H_t/198
# Propiedad de las ofertas. Por defecto, cada bloque (nudo × tipo) es un agente independiente. Con --agrupar,
# todos los bloques de los tipos indicados son de UN agregador (p. ej., Octopus en ENWL) y la prueba de pivotal
# se hace con su volumen firme total: un agregador es pivotal si sin TODOS sus bloques no se cubre V.
AGRUPAR: frozenset[str] = frozenset()
UN_AGREGADOR = False      # True: todos los tipos de AGRUPAR son del MISMO agregador (p. ej. RES,VE,BAT)


def propietario(o: S.Oferta) -> str:
    if o.tipo not in AGRUPAR:
        return o.id
    return "AGR" if UN_AGREGADOR else f"AGR_{o.tipo}"
K_SRAD = S.SRAD_EUR_MW_H * S.HORAS_VENTANA / 1e3            # k€/MW·año al precio del SRAD
RANGOS = {   # (mínimo, máximo) · fuente
    "fr_ci": (0.05, 0.25),        # Gils 2014 T6 × Gils 2016 T6 (≈ 11 %); 25 % ≈ potencial teórico
    "fr_res": (0.05, 0.15),       # Gils 2014 T5/T7 (España) × Gils 2016 T6: ≈ 116 W/hogar a las 20 h de invierno
                                  # sobre ≈ 0,76 kW/hogar (3,06 MW / 4034 hogares) ≈ 15 % (optimista, según Gils)
    "u_coste_ci": (0.0, 1.0),     # 0 = coste Gils 2016 (1,5 k€/MW·año) · 1 = precio SRAD 2.º sem. 2026 (8,4)
    "u_coste_res": (0.0, 1.0),    # 0 = 2 × SRAD (16,9) · 1 = coste Gils 2016 residencial (37,6)
    "fiab_ci": (0.80, 0.95),      # SPEN FUSION 2023: 82 % → NGED 2024/25: > 90 % (media)
    "fiab_res": (0.80, 1.00),     # NGED 2024/25: hogares 100 %; cota baja FUSION 82 %
    "fiab_ve": (0.80, 0.95),      # NGED 2024/25: cargadores de VE 89,6 %
    "u_ve": (0.0, 1.0),           # 0 = caso central Hu 2025 (10 %, 40 $/mes) · 1 = encuesta (51 %, ≈ 34 $/año)
    "tasa_bat": (0.0658, 0.12),   # Art. 1 / ACER PC-2026-E-04
    "captura": (0.70, 1.00),      # B15
    "theta": (0.0, 1.0),          # margen del pivotal sobre su coste (fracción del hueco hasta R)
    "psi": (0.0, 1.0),            # sobreoferta de los no pivotales en pay-as-bid hacia el precio de cierre
    "mu": (0.0, 0.10),            # margen de los no pivotales en precio uniforme
}


def sortear(rng: np.random.Generator, n: int) -> pd.DataFrame:
    return pd.DataFrame({k: rng.uniform(a, b, n) for k, (a, b) in RANGOS.items()})


class Datos:
    def __init__(self) -> None:
        nd = pd.read_csv(S.NECESIDAD)
        self.V = float(nd.need_mw.max())
        self.horas_util = int((nd.need_mw > 0).sum())
        self.R = S.TECHO_KEUR / self.V
        self.pv = pd.read_csv(S.PROVEEDORES)
        cb = pd.read_csv(S.CURVA_BAT)
        cb = cb[(cb.modo == S.BAT["modo"]) & np.isclose(cb.x, S.BAT["x"])].sort_values("tasa_tercero")
        if len(cb) < 2:
            sys.exit("Faltan filas de la batería (modo ventana, x = 1) en curva_oferta_bateria.csv")
        self.bat = cb
        self.c_ci_gils = S.coste_gils_keur_mw("CI", self.horas_util)
        self.c_res_gils = S.coste_gils_keur_mw("RES", self.horas_util)
        ve = self.pv[self.pv.categoria == "ve_hogar_libre"]
        self.n_ve = float(ve.energia_anual_mwh.sum()) * 1e3 / S.KWH_ANIO_VE
        self.p_ve = float(ve.p_min_H_mw.sum())

    def bateria(self, tasa: float, captura: float) -> S.Oferta:
        b = self.bat
        C = np.interp(tasa, b.tasa_tercero, b.C_fijo_keur + b.C_var_keur,
                      left=None, right=None)
        if tasa > b.tasa_tercero.max():   # extrapolación lineal con la última pendiente
            t1, t2 = b.tasa_tercero.iloc[-2:]
            c1, c2 = (b.C_fijo_keur + b.C_var_keur).iloc[-2:]
            C = c2 + (c2 - c1) / (t2 - t1) * (tasa - t2)
        r = b.iloc[(b.tasa_tercero - tasa).abs().argmin()]
        tot = C - (captura * r.ingreso_arb_keur - r.degradacion_keur)
        q = float(r.compromiso_mw)
        return S.Oferta("BAT_tercero", "BAT", q, tot / q, tot / q, 1.0, False)

    def ofertas(self, p: pd.Series) -> list[S.Oferta]:
        g_ci, g_res = self.c_ci_gils * FACTOR_GILS, self.c_res_gils * FACTOR_GILS
        c_ci = g_ci + p.u_coste_ci * (K_SRAD - g_ci)
        lo = 2 * K_SRAD if C_RES_MIN is None else C_RES_MIN
        c_res = lo + p.u_coste_res * (g_res - lo)
        out = []
        for r in self.pv.itertuples():
            pm = float(r.p_min_H_mw)
            if pm <= 1e-6:
                continue
            if r.categoria == "comercial_industrial":
                out.append(S.Oferta(f"CI{r.bus}", "CI", p.fr_ci * pm, c_ci, c_ci, p.fiab_ci, True))
            elif r.categoria == "residencial":
                out.append(S.Oferta(f"RES{r.bus}", "RES", p.fr_res * pm, c_res, c_res, p.fiab_res, True))
        c0, c1 = S.VE_CASOS["central"], S.VE_CASOS["optimista"]
        part = c0["participacion"] + p.u_ve * (c1["participacion"] - c0["participacion"])
        usd = np.exp(np.log(c0["usd_anio_por_ve"]) + p.u_ve * (np.log(c1["usd_anio_por_ve"])
                                                               - np.log(c0["usd_anio_por_ve"])))
        q = part * self.p_ve
        if q > 1e-6:
            capt = part * self.n_ve * usd / S.USD_POR_EUR / 1e3
            act = S.ACTIVACION_VE_EUR_MWH * q * self.horas_util / 1e3
            c = (capt + act) / q
            out.append(S.Oferta("VE_agregado", "VE", q, c, c, p.fiab_ve, True))
        return out


def estrategico(of: list[S.Oferta], V: float, R: float, regla: str, p: pd.Series) -> list[S.Oferta]:
    # Solo compiten de verdad las ofertas cuyo coste cabe bajo la reserva: las demás no pueden ser aceptadas
    # y no quitan a nadie la condición de pivotal.
    creible = [o.coste_keur_mw < R * S.util(o, V) / o.q_mw for o in of]
    firme = sum(o.firme for o, c in zip(of, creible) if c)
    firme_prop: dict[str, float] = {}
    for o, c in zip(of, creible):
        if c:
            firme_prop[propietario(o)] = firme_prop.get(propietario(o), 0.0) + o.firme
    p_hat = None
    if regla == "pay_as_bid":   # precio de cierre que esperan: el uniforme con ofertas a coste
        ref = S.liquidar(of, V, S.TECHO_KEUR, "uniforme")
        p_hat = ref.get("p_marg") if ref["resuelve"] else R
    out = []
    for o in of:
        tope = R * S.util(o, V) / o.q_mw                  # oferta por MW de q equivalente a R por MW firme
        if o.coste_keur_mw >= tope:                       # no puede ganar: oferta su coste
            b = o.coste_keur_mw
        elif firme - firme_prop.get(propietario(o), 0.0) < V - 1e-9:   # pivotal (su propietario): retiene / pide margen
            b = o.coste_keur_mw + p.theta * (tope - o.coste_keur_mw)
        elif regla == "pay_as_bid":                       # sobreoferta hacia el precio esperado
            objetivo = min(tope, p_hat * S.util(o, V) / o.q_mw)
            b = min(tope, o.coste_keur_mw + p.psi * max(0.0, objetivo - o.coste_keur_mw))  # ψ > 1: se pasa de p̂
        else:
            b = min(tope, o.coste_keur_mw * (1 + p.mu))
        out.append(replace(o, oferta_keur_mw=b))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=5000)
    ap.add_argument("--agrupar", default="",
                    help="tipos con un único agregador, separados por comas (p. ej. RES,VE o RES,VE,CI)")
    ap.add_argument("--un-agregador", action="store_true",
                    help="con --agrupar: todos esos tipos son de un mismo propietario (si no, uno por tipo)")
    ap.add_argument("--coste-res-min", type=float, default=None,
                    help="extremo bajo del coste residencial en k€/MW·año (por defecto 2 × SRAD)")
    ap.add_argument("--psi-max", type=float, default=1.0,
                    help="cota superior de ψ (sobreoferta en pay-as-bid); > 1 = las ofertas escalan por encima de p̂")
    args = ap.parse_args()
    global SAL_SORTEOS, SAL_RESUMEN, SAL_SENS, C_RES_MIN, AGRUPAR, UN_AGREGADOR
    if args.agrupar:
        AGRUPAR = frozenset(t.strip().upper() for t in args.agrupar.split(","))
        UN_AGREGADOR = args.un_agregador
        suf = "_agr" + "".join(sorted(AGRUPAR)).lower() + ("_uno" if UN_AGREGADOR else "")
        SAL_SORTEOS, SAL_RESUMEN, SAL_SENS = (x.with_name(x.stem + suf + x.suffix)
                                              for x in (SAL_SORTEOS, SAL_RESUMEN, SAL_SENS))
        print(f"Sensibilidad: {'UN agregador para' if UN_AGREGADOR else 'un agregador por tipo en'} {sorted(AGRUPAR)}")
    RANGOS["psi"] = (0.0, args.psi_max)
    if args.coste_res_min is not None:
        C_RES_MIN = args.coste_res_min
        suf = f"_resmin{args.coste_res_min:g}"
        SAL_SORTEOS, SAL_RESUMEN, SAL_SENS = (x.with_name(x.stem + suf + x.suffix)
                                              for x in (SAL_SORTEOS, SAL_RESUMEN, SAL_SENS))
        print(f"Sensibilidad: coste residencial ~ U({args.coste_res_min:g}, Gils) k€/MW·año")
    if args.psi_max != 1.0:
        suf = f"_psi{args.psi_max:g}"
        SAL_SORTEOS, SAL_RESUMEN, SAL_SENS = (x.with_name(x.stem + suf + x.suffix)
                                              for x in (SAL_SORTEOS, SAL_RESUMEN, SAL_SENS))
        print(f"Sensibilidad: ψ ~ U(0, {args.psi_max:g})")
    d = Datos()
    rng = np.random.default_rng(SEMILLA)
    P = sortear(rng, args.n)
    filas = []
    for i, p in P.iterrows():
        of = d.ofertas(p)
        bat = [d.bateria(p.tasa_bat, p.captura)]
        dr = sorted(of, key=lambda o: -o.firme)
        for con_bat in (False, True):
            for n in range(1, min(N_MAX, len(dr)) + 1):
                base = dr[:n] + (bat if con_bat else [])
                for regla in ("pay_as_bid", "uniforme"):
                    r = S.liquidar(estrategico(base, d.V, d.R, regla, p), d.V, S.TECHO_KEUR, regla)
                    filas.append((i, con_bat, n, regla, r["resuelve"], r["pago_keur"], r["m"],
                                  len([x for x in str(r.get("pivotales", "")).split(";") if x]),
                                  len({propietario(o) for o in dr[:n]})))
        if (i + 1) % 500 == 0:
            print(f"  {i + 1}/{args.n} sorteos")
    L = pd.DataFrame(filas, columns=["sorteo", "con_bateria", "N_demanda", "regla", "resuelve",
                                     "pago_keur", "m", "n_pivotales", "n_agentes"])
    L = L.merge(P.rename_axis("sorteo").reset_index(), on="sorteo")
    SAL_SORTEOS.parent.mkdir(parents=True, exist_ok=True)
    L.round(5).to_csv(SAL_SORTEOS, index=False)

    g = L.groupby(["con_bateria", "regla", "N_demanda"])
    res = pd.DataFrame({"p_cubre": g.resuelve.mean(),
                        "m_p05": g.m.quantile(0.05), "m_mediana": g.m.median(), "m_p95": g.m.quantile(0.95),
                        "p_algun_pivotal": g.n_pivotales.apply(lambda s: (s > 0).mean())}).reset_index()
    res.round(3).to_csv(SAL_RESUMEN, index=False)

    sens = []
    for (cb, regla), G in L[L.resuelve].groupby(["con_bateria", "regla"]):
        for k in RANGOS:
            sens.append({"con_bateria": cb, "regla": regla, "parametro": k,
                         "spearman_m": G[k].rank().corr(G.m.rank())})
    sens = pd.DataFrame(sens)
    sens.round(3).to_csv(SAL_SENS, index=False)

    pd.set_option("display.width", 200)
    for cb in (False, True):
        t = res[res.con_bateria == cb].pivot_table(index="N_demanda", columns="regla",
                                                   values=["p_cubre", "m_p05", "m_mediana", "m_p95"])
        print(f"\n{'Con' if cb else 'Sin'} batería — P(se cubre V) y m (p5 / mediana / p95):")
        print(t.round(2).to_string())
    print("\nSensibilidad (Spearman de m con cada parámetro, sorteos que se cubren):")
    print(sens.pivot_table(index="parametro", columns=["con_bateria", "regla"], values="spearman_m")
          .round(2).sort_values((True, "pay_as_bid"), key=abs, ascending=False).to_string())
    if AGRUPAR:
        print("\nAgentes distintos por N (bloques de demanda): "
              + ", ".join(f"N={n}: {a:.1f}" for n, a in L.groupby("N_demanda").n_agentes.mean().items()))
    print(f"\nEscrito {SAL_SORTEOS}, {SAL_RESUMEN} y {SAL_SENS}")


if __name__ == "__main__":
    main()
