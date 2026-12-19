"""Artículo 2 · trayectoria 2029–2050: ¿cuántos años aplaza el refuerzo un mercado local de flexibilidad?

Cada año t:
  · necesidad V(t), horas H(t): carga horaria de las líneas interpolada como en B6 (b6_van.interp: 2025 base,
    2030 y 2050 sin actuar) y convertida a MW con la sensibilidad ajustada en 2030 (≈ 19,55 %/MW);
  · oferta de demanda: demanda de cada nudo y categoría a las 20 h del 15-01 interpolada entre
    proveedores_2030.csv y proveedores_sin_actuar_2050_anual.csv;
  · batería del tercero: coste fijo del emplazamiento + coste por MW (curva de oferta, x = 1, ventana),
    escalado a q = V(t);
  · reserva R(t): reserva_van.csv (valor de aplazar un año las líneas evitadas);
  · subasta con todos los proveedores aguas abajo, ofertas estratégicas y los mismos sorteos en todos
    los años (números aleatorios comunes), con y sin batería y con las dos reglas de pago.
Salidas: results/articulo2/trayectoria.csv (resumen por año) y trayectoria_sorteos.csv.

Ligero (≈ 1 min con 400 sorteos). Uso desde la raíz del repo:
    nice -n 19 python scripts/articulo2/a2_trayectoria.py --n 400
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_curva_oferta_bateria as CB  # noqa: E402
import a2_montecarlo as MC  # noqa: E402
import a2_subasta as S  # noqa: E402

# ---------------------------------------------------------------- parámetros
ANIOS = range(2029, 2051)
LINEAS_NECESIDAD = ("Line 1-2", "Line 2-3")
RAICES_SERIES = (Path("results/comparacion_anual"), Path("results"))
PROV_2030 = Path("results/articulo2/proveedores_2030.csv")
PROV_2050 = Path("results/articulo2/proveedores_sin_actuar_2050_anual.csv")
RESERVA = Path("results/articulo2/reserva_van.csv")
SALIDA = Path("results/articulo2/trayectoria.csv")
SALIDA_S = Path("results/articulo2/trayectoria_sorteos.csv")
TOL_V2030 = 0.05                       # aviso si V(2030) corregida se aleja más de un 5 % de la de 2030
# Las series sin_actuar de B6 llevan el trafo 0-1 a 25 MVA (Art. 1, nota del 17-11): la 2-3 sale al 83,0 % en
# 2030 frente al 82,34 % con el trafo reforzado (ac_comparison del híbrido). Se corrigen todas las cargas por
# K = máx. ac_comparison (sin batería) / máx. de las series de B6 en 2030, como el factor F12 del Art. 1.


def buscar_series(variante: str = "") -> dict[int, pd.DataFrame]:
    v = f"_{variante}" if variante else ""
    rel = {2025: Path(f"2030_anual{v}/base/lineas.csv"), 2030: Path(f"2030_anual{v}/sin_actuar/lineas.csv"),
           2050: Path(f"2050_anual{v}/sin_actuar/lineas.csv")}
    raices = (Path(f"results/comparacion_anual{v}"),) if v else RAICES_SERIES
    for raiz in raices:
        if all((raiz / p).exists() for p in rel.values()):
            print(f"Series de B6: {raiz}")
            out = {}
            for a, p in rel.items():
                li = pd.read_csv(raiz / p)
                out[a] = pd.DataFrame({n: li[li.nombre == n].sort_values("hora").carga_pct.to_numpy()
                                       for n in LINEAS_NECESIDAD})
            return out
    sys.exit("No encuentro las series de B6 (…/2030_anual/{base,sin_actuar}/lineas.csv). "
             "Mira la variable C de scripts/revision/b6_van.py y ajusta RAICES_SERIES.")


def interp(series: dict[int, pd.DataFrame], t: int) -> pd.DataFrame:      # igual que b6_van.interp
    a, b = (2025, 2030) if t <= 2030 else (2030, 2050)
    w = (t - a) / (b - a)
    return series[a] * (1 - w) + series[b] * w


def proveedores(t: int) -> pd.DataFrame:
    p30, p50 = pd.read_csv(PROV_2030), pd.read_csv(PROV_2050)
    k = ["bus", "categoria"]
    m = p30[k + ["p_punta_necesidad_mw", "energia_anual_mwh"]].merge(
        p50[k + ["p_punta_necesidad_mw", "energia_anual_mwh"]], on=k, how="outer", suffixes=("_30", "_50")).fillna(0.0)
    w = (t - 2030) / 20
    out = m[k].copy()
    out["p_min_H_mw"] = np.maximum(0.0, m.p_punta_necesidad_mw_30 * (1 - w) + m.p_punta_necesidad_mw_50 * w)
    out["energia_anual_mwh"] = np.maximum(0.0, m.energia_anual_mwh_30 * (1 - w) + m.energia_anual_mwh_50 * w)
    return out


def bateria(d: MC.Datos, tasa: float, captura: float, q: float) -> S.Oferta:
    b = d.bat
    t = b.tasa_tercero.to_numpy()

    def ext(y):   # interpolación lineal en la tasa, con extrapolación por la última pendiente
        y = y.to_numpy()
        return float(np.interp(tasa, t, y)) if tasa <= t[-1] else float(y[-1] + (y[-1] - y[-2]) / (t[-1] - t[-2]) * (tasa - t[-1]))
    F = ext(b.C_fijo_keur)
    r = b.iloc[int(np.abs(t - tasa).argmin())]
    q1 = float(r.compromiso_mw)
    var_mw = (ext(b.C_var_keur) - (captura * r.ingreso_arb_keur - r.degradacion_keur)) / q1
    tot = F + var_mw * q
    return S.Oferta("BAT_tercero", "BAT", q, tot / q, tot / q, 1.0, False)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--agrupar", default="", help="como en a2_montecarlo.py, p. ej. RES,VE o RES,VE,BAT")
    ap.add_argument("--un-agregador", action="store_true", help="como en a2_montecarlo.py")
    ap.add_argument("--limite", type=float, default=None,
                    help="límite de carga en %% (por defecto el de a2_curva_oferta_bateria, 80 %%); p. ej. 77.4")
    ap.add_argument("--variante", default="",
                    help="variante de B13 del Art. 1 (p. ej. a24 = año 2024): lee results/comparacion_anual_<v>/")
    args = ap.parse_args()
    global SALIDA, SALIDA_S
    if args.limite is not None and args.limite != CB.LIMITE_PCT:
        CB.LIMITE_PCT = args.limite
        suf_l = f"_lim{args.limite:g}"
        SALIDA, SALIDA_S = (x.with_name(x.stem + suf_l + x.suffix) for x in (SALIDA, SALIDA_S))
        print(f"Sensibilidad: límite de carga del {args.limite:g} % · sufijo {suf_l}")
    if args.variante:
        suf_v = f"_{args.variante}"
        SALIDA, SALIDA_S = (x.with_name(x.stem + suf_v + x.suffix) for x in (SALIDA, SALIDA_S))
        print(f"Robustez: variante {args.variante} de B13 · sufijo {suf_v} "
              "(proveedores, reserva y K del caso base 2025)")
    if args.agrupar:
        MC.AGRUPAR = frozenset(t.strip().upper() for t in args.agrupar.split(","))
        MC.UN_AGREGADOR = args.un_agregador
        suf = "_agr" + "".join(sorted(MC.AGRUPAR)).lower() + ("_uno" if MC.UN_AGREGADOR else "")
        SALIDA, SALIDA_S = (x.with_name(x.stem + suf + x.suffix) for x in (SALIDA, SALIDA_S))
        print(f"Sensibilidad: {'UN agregador para' if MC.UN_AGREGADOR else 'un agregador por tipo en'} "
              f"{sorted(MC.AGRUPAR)} · sufijo {suf}")
    dz = pd.read_csv(CB.A.DESIGN)
    bus = int(dz.loc[dz.installed == 1, "bus"].iloc[0])
    _, s, r2, _, W = CB.necesidad(bus, CB.LIMITE_PCT)          # sensibilidad %/MW y ventana (calendario)
    series_base = buscar_series()
    ac = pd.read_parquet(CB.AC)[("sin_bess", "max_line_loading_pct")].to_numpy(float)
    K = float(ac.max() / interp(series_base, 2030).to_numpy().max())   # corrección del trafo: siempre del caso base
    series = buscar_series(args.variante) if args.variante else series_base
    print(f"Corrección por el trafo reforzado: K = {K:.4f}")
    res = pd.read_csv(RESERVA).set_index("anio").reserva_keur
    d = MC.Datos()
    V30_ref = d.V
    P = MC.sortear(np.random.default_rng(MC.SEMILLA), args.n)
    filas, resumen = [], []
    for t in ANIOS:
        L = K * interp(series, t).to_numpy()
        need = np.clip((L - CB.LIMITE_PCT) / s, 0, None).max(axis=1)
        H = need > 0
        V = float(need.max())
        if t == 2030 and abs(V - V30_ref) > TOL_V2030 * V30_ref:
            print(f"AVISO: V(2030) con las series de B6 = {V:.3f} MW frente a {V30_ref:.3f} (ac_comparison)")
        if V <= 1e-6:
            resumen.append({"anio": t, "V_mw": 0.0, "horas": 0})
            continue
        R = float(res.loc[t])
        S.TECHO_KEUR = R                                         # la usa MC.estrategico para p̂
        d.V, d.R, d.horas_util = V, R / V, int(H.sum())
        d.pv = proveedores(t)
        ve = d.pv[d.pv.categoria == "ve_hogar_libre"]
        d.n_ve = float(ve.energia_anual_mwh.sum()) * 1e3 / S.KWH_ANIO_VE
        d.p_ve = float(ve.p_min_H_mw.sum())
        fila_res = {"anio": t, "V_mw": V, "horas": int(H.sum()), "horas_fuera_ventana": int((H & ~W).sum()),
                    "reserva_keur": R}
        for i, p in P.iterrows():
            of = d.ofertas(p)
            firme_dr = sum(o.firme for o in of)
            bat = [bateria(d, p.tasa_bat, p.captura, V)]
            for con_bat in (False, True):
                base = of + (bat if con_bat else [])
                for regla in ("pay_as_bid", "uniforme"):
                    r = S.liquidar(MC.estrategico(base, V, d.R, regla, p), V, R, regla)
                    filas.append((t, i, con_bat, regla, r["resuelve"], r["pago_keur"], r["m"], firme_dr,
                                  bat[0].coste_keur_mw <= d.R))   # la batería (q = V) cabe bajo la reserva
        resumen.append(fila_res)
    L = pd.DataFrame(filas, columns=["anio", "sorteo", "con_bateria", "regla", "resuelve", "pago_keur", "m", "firme_dr_mw",
                                     "bat_cabe"])
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    L.round(4).to_csv(SALIDA_S, index=False)
    g = L.groupby(["anio", "con_bateria", "regla"])
    est = pd.DataFrame({"p_cubre": g.resuelve.mean(), "m_mediana": g.m.median(), "m_p05": g.m.quantile(0.05),
                        "pago_mediana_keur": g.pago_keur.median(), "firme_dr_mediana_mw": g.firme_dr_mw.median(),
                        "p_bat_cabe": g.bat_cabe.mean()}).reset_index()
    out = pd.DataFrame(resumen).merge(est, on="anio", how="left")
    out.round(4).to_csv(SALIDA, index=False)

    pd.set_option("display.width", 220)
    print(f"Sensibilidad {s:.2f} %/MW (R² = {r2:.3f}) · {args.n} sorteos por año")
    base = out[(out.regla == "pay_as_bid") & (~out.con_bateria)][["anio", "V_mw", "horas", "horas_fuera_ventana",
                                                                  "reserva_keur", "firme_dr_mediana_mw", "p_bat_cabe"]]
    piv = out.pivot_table(index="anio", columns=["con_bateria", "regla"], values=["p_cubre", "m_mediana"])
    piv.columns = [f"{v}|{'bat' if cb else 'sin'}|{'PAB' if rg == 'pay_as_bid' else 'UNI'}" for v, cb, rg in piv.columns]
    print(base.set_index("anio").round(3).to_string())
    print(piv.round(2).to_string())
    for cb in (False, True):
        x = out[(out.con_bateria == cb) & (out.regla == "pay_as_bid")]
        ok = x[x.p_cubre >= 0.9].anio
        print(f"{'Con' if cb else 'Sin'} batería: último año con P(cubre) ≥ 0,9 → {int(ok.max()) if len(ok) else '—'}")
    print(f"Escrito {SALIDA} y {SALIDA_S}")


if __name__ == "__main__":
    main()
