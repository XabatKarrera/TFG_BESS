"""B14 + B8 (revisión EPSR): costes de §4.4 con Δ pérdidas y sensibilidad de precios.

Uso (desde la raíz del repo):

    python scripts/revision/b14_b8_costes.py                 # B14 + B8 (costes de red en € de 2025)

B14. Δ pérdidas de cada caso de sensibilidad frente al "sin actuar" de su misma variante,
valoradas al precio de mercado horario (el de sin_actuar, como en valoracion.py):
  - refuerzo_*: results/<a>/sensibilidades/refuerzo_<a>_anual_<v>/diagnostico/horas.csv
  - baterías / híbrido / flex: ('con_bess','losses_mw') de ac_comparison.parquet
  - referencia: diagnóstico de sin_actuar_<a>_anual_<v> si existe (variantes que cambian
    demanda o FV); si no (B10/B25/B50, margen_total, flex), el sin_actuar base.
Comprobación previa: reproduce delta_perdidas_eur_anio de costes.csv para los casos base.

B8. Para cada alternativa base de costes.csv:
  - factor IPC sobre la parte de red (Orden IET/2660/2015: inversión y O&M de líneas/trafos);
  - tasa del tercero 8 % y 10 % sobre la anualización de las baterías (15 años);
la red sigue al 6,58 % y 40 años. Comprobación previa: reconstruye coste_anual_red_eur_anio.

Salidas: results/revision/B14/ y results/revision/B8/ (csv + json con commit y fecha).
"""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

R = Path("results")
RATE_NET, LIFE_NET, LIFE_BAT = 0.0658, 40, 15
VARIANTES_PROPIAS = ("fvt3", "ve_libre", "ci160", "fvt9", "fvt30")  # cambian demanda o FV
TOL_EUR = 1.0


def crf(r: float, n: int) -> float:
    return r / (1.0 - (1.0 + r) ** -n)


def commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "desconocido"


def precio(anio: str) -> np.ndarray:
    # Precio de mercado (OMIE 2025) del caso con arbitraje. 2050 no tiene baterias_2050_anual: se usa el
    # mismo perfil de 2030 (ambos años usan OMIE 2025); comprobar_b14 lo valida contra costes.csv de 2050.
    f = R / anio / f"baterias_{anio}_anual" / "profiles.parquet"
    if not f.exists():
        f = R / "2030" / "baterias_2030_anual" / "profiles.parquet"
    p = pd.read_parquet(f).price_eur_mwh.to_numpy()
    assert p.std() > 1.0, f"{anio}: el precio de {f} no es horario de mercado"
    return p


def perdidas_diag(d: Path) -> np.ndarray:
    return pd.read_csv(d / "diagnostico" / "horas.csv").perdidas_mw.to_numpy()


def perdidas_ac(d: Path) -> np.ndarray:
    return pd.read_parquet(d / "ac_comparison.parquet")[("con_bess", "losses_mw")].to_numpy()


def referencia(anio: str, nombre: str) -> tuple[np.ndarray, str]:
    for v in VARIANTES_PROPIAS:
        if nombre.endswith("_" + v):
            d = R / anio / "sensibilidades" / f"sin_actuar_{anio}_anual_{v}"
            if not (d / "diagnostico" / "horas.csv").exists():
                raise FileNotFoundError(f"falta el diagnóstico de {d.name}")
            return perdidas_diag(d), d.name
    return perdidas_diag(R / anio / f"sin_actuar_{anio}_anual"), f"sin_actuar_{anio}_anual"


def comprobar_b14(costes: pd.DataFrame) -> list[str]:
    msgs = []
    # Se compara con las tablas que valoró costes.csv (results/comparacion_anual/<a>_anual/<clave>/horas.csv).
    # Ojo: results/2030/refuerzo_2030_anual/diagnostico/horas.csv es un diagnóstico antiguo (383,9 MWh frente
    # a 370,05 MWh de la comparación) y no se usa.
    for anio in ("2030", "2050"):
        p = precio(anio)
        c = R / "comparacion_anual" / f"{anio}_anual"
        ref = pd.read_csv(c / "sin_actuar" / "horas.csv").perdidas_mw.to_numpy()
        assert abs(ref.sum() - perdidas_diag(R / anio / f"sin_actuar_{anio}_anual").sum()) < 1e-3, \
            f"{anio}: el sin_actuar de la comparación no coincide con results/{anio}/sin_actuar_{anio}_anual"
        for clave in ("refuerzo", "baterias_plano", "baterias_hibrido"):
            f = c / clave / "horas.csv"
            if not f.exists():
                continue
            x = pd.read_csv(f).perdidas_mw.to_numpy()
            mio = float((p * (x - ref)).sum())
            fila = costes[(costes.anio == f"{anio}_anual") & (costes.clave == clave)]
            if fila.empty:
                continue
            suyo = float(fila.delta_perdidas_eur_anio.iloc[0])
            ok = abs(mio - suyo) <= TOL_EUR
            msgs.append(f"{anio} {clave}: Δpérdidas {mio:,.2f} vs costes.csv {suyo:,.2f} → {'OK' if ok else 'NO CUADRA'}")
            if not ok:
                raise SystemExit("\n".join(msgs) + "\nB14: la valoración no reproduce costes.csv; no sigo.")
    return msgs


def b14() -> pd.DataFrame:
    filas = []
    for anio in ("2030", "2050"):
        p = precio(anio)
        for d in sorted((R / anio / "sensibilidades").iterdir()):
            n = d.name
            # Solo las sensibilidades del §4.4 (año completo, red CIGRE): fuera días representativos,
            # red repartida (B3), B4, B7 y las variantes sin margen.
            if any(m in n for m in ("_rd", "_rep", "b4_", "b7c_", "_sin_margen")):
                continue
            if n.startswith("refuerzo_") and (d / "diagnostico" / "horas.csv").exists():
                x, fuente = perdidas_diag(d), "diagnostico"
                acc = R / anio / "sensibilidades" / n.replace("refuerzo_", "sin_actuar_") / "repotenciacion" / "acciones.csv"
                coste_sin = float(pd.read_csv(acc).anual_eur.sum()) if acc.exists() else np.nan
            elif (d / "ac_comparison.parquet").exists():
                x, fuente, coste_sin = perdidas_ac(d), "ac_comparison", np.nan
            else:
                continue
            ref, ref_n = referencia(anio, n)
            assert len(x) == len(ref) == len(p), f"{n}: longitudes distintas"
            dmwh = float((x - ref).sum())
            deur = float((p * (x - ref)).sum())
            filas.append(dict(anio=anio, caso=n, fuente=fuente, referencia=ref_n,
                              perdidas_mwh=round(float(x.sum()), 3), perdidas_ref_mwh=round(float(ref.sum()), 3),
                              delta_perdidas_mwh=round(dmwh, 3), delta_perdidas_keur=round(deur / 1e3, 2),
                              coste_sin_perdidas_keur=round(coste_sin / 1e3, 2) if coste_sin == coste_sin else np.nan,
                              coste_con_perdidas_keur=round((coste_sin + deur) / 1e3, 2) if coste_sin == coste_sin else np.nan))
    return pd.DataFrame(filas)


def _ipc_retirado(valor):
    raise SystemExit("--ipc está retirado: los costes de red ya salen en € de 2025 "
                     "(reinforcement.price_index en config/defaults.yaml). Lánzalo sin --ipc.")


def b8(costes: pd.DataFrame, ipc: float | None) -> tuple[pd.DataFrame, list[str]]:
    filas, msgs = [], []
    for r in costes.itertuples():
        anio = r.anio.split("_")[0]
        acc = R / anio / f"sin_actuar_{anio}_anual" / "repotenciacion" / "acciones.csv"
        acts = pd.read_csv(acc)
        if r.clave == "sin_actuar":
            continue
        if r.clave == "refuerzo":
            red = acts
        elif "hibrido" in r.clave or r.clave.startswith("flex"):
            red = acts[acts.tipo.astype(str).str.startswith("trafo")]
        else:
            red = acts.iloc[0:0]
        capex_red, om_red = float(red.capex_eur.sum()), float(red.om_eur_year.sum())
        capex_bat = float(r.inversion_eur) - capex_red
        om_bat = float(r.om_eur_anio) - om_red
        resto = float(r.degradacion_eur_anio) + float(r.delta_perdidas_eur_anio) + float(r.flexibilidad_eur_anio)

        def total(f_ipc: float, r_bat: float) -> float:
            return (f_ipc * (capex_red * crf(RATE_NET, LIFE_NET) + om_red)
                    + capex_bat * crf(r_bat, LIFE_BAT) + om_bat + resto)

        base = total(1.0, RATE_NET)
        ok = abs(base - float(r.coste_anual_red_eur_anio)) <= TOL_EUR
        msgs.append(f"{r.anio} {r.clave}: reconstruido {base:,.2f} vs costes.csv {r.coste_anual_red_eur_anio:,.2f}"
                    f" → {'OK' if ok else 'NO CUADRA (revisar el reparto red/batería)'}")
        fila = dict(anio=r.anio, clave=r.clave, capex_red_eur=round(capex_red, 2), capex_bat_eur=round(capex_bat, 2),
                    reconstruye=ok, base_keur=round(base / 1e3, 2),
                    r8_keur=round(total(1.0, 0.08) / 1e3, 2), r10_keur=round(total(1.0, 0.10) / 1e3, 2))
        if ipc:
            fila.update(ipc_keur=round(total(ipc, RATE_NET) / 1e3, 2),
                        ipc_r8_keur=round(total(ipc, 0.08) / 1e3, 2), ipc_r10_keur=round(total(ipc, 0.10) / 1e3, 2))
        filas.append(fila)
    return pd.DataFrame(filas), msgs


def _partes(costes: pd.DataFrame, anio: str, clave: str, solo_trafos: bool) -> dict:
    """Reparto de una fila de costes.csv en red (IET/2660/2015) y batería, como en b8()."""
    r = costes[(costes.anio == f"{anio}_anual") & (costes.clave == clave)].iloc[0]
    acts = pd.read_csv(R / anio / f"sin_actuar_{anio}_anual" / "repotenciacion" / "acciones.csv")
    red = acts[acts.tipo.astype(str).str.startswith("trafo")] if solo_trafos else acts
    capex_red, om_red = float(red.capex_eur.sum()), float(red.om_eur_year.sum())
    return dict(r=r, red_anual=capex_red * crf(RATE_NET, LIFE_NET) + om_red,
                capex_bat=float(r.inversion_eur) - capex_red, om_bat=float(r.om_eur_anio) - om_red)


def precio_techo(costes: pd.DataFrame, ipc: float | None) -> tuple[pd.DataFrame, list[str]]:
    """Precio techo con IPC y tasa del tercero (definiciones del resumen del 05-11).

    2050: p* = (C_ref − C_hyb,0) / Q, con C_hyb,0 = coste del híbrido con flexibilidad sin el pago
          de flexibilidad y Q = MWh/año de reducción. La tasa del tercero no aplica (sin batería).
    2030: techo = C_ref − (red del híbrido con arbitraje + sus Δ pérdidas); coste neto del tercero =
          batería anualizada a la tasa r + O&M + degradación − ahorro por arbitraje; m_max = 1 − coste/techo.
    Comprobación (€ de 2025, 16-11) con r = 6,58 %: 46,5 / 60,1 €/MWh y ≈75,5 / 21,4 k€/año / 71,7 %.
    """
    filas, msgs = [], []
    fs = [1.0] + ([ipc] if ipc else [])
    # 2050
    ref = _partes(costes, "2050", "refuerzo", False)
    hyb = _partes(costes, "2050", "flex_hibrido", True)
    q = float(hyb["r"].flexibilidad_mwh_anio)
    for f in fs:
        for con_perd in (True, False):
            dl_ref = float(ref["r"].delta_perdidas_eur_anio) if con_perd else 0.0
            dl_hyb = float(hyb["r"].delta_perdidas_eur_anio) if con_perd else 0.0
            c_ref = f * ref["red_anual"] + dl_ref
            c_hyb0 = f * hyb["red_anual"] + dl_hyb
            filas.append(dict(anio=2050, ipc=f, perdidas=con_perd, tasa_tercero=np.nan, Q_mwh=round(q, 1),
                              C_ref_keur=round(c_ref / 1e3, 2), C_hyb0_keur=round(c_hyb0 / 1e3, 2),
                              p_techo=round((c_ref - c_hyb0) / q, 2), unidad="EUR/MWh"))
    # 2030
    ref = _partes(costes, "2030", "refuerzo", False)
    hyb = _partes(costes, "2030", "baterias_hibrido_arbitraje", True)
    h = hyb["r"]
    for f in fs:
        techo = f * ref["red_anual"] + float(ref["r"].delta_perdidas_eur_anio) - (f * hyb["red_anual"] + float(h.delta_perdidas_eur_anio))
        for r_t in (RATE_NET, 0.08, 0.10):
            coste_t = (hyb["capex_bat"] * crf(r_t, LIFE_BAT) + hyb["om_bat"] + float(h.degradacion_eur_anio)
                       + float(h.arbitraje_eur_anio))
            filas.append(dict(anio=2030, ipc=f, perdidas=True, tasa_tercero=r_t, Q_mwh=np.nan,
                              techo_keur=round(techo / 1e3, 2), coste_tercero_keur=round(coste_t / 1e3, 2),
                              m_max_pct=round(100 * (1 - coste_t / techo), 1), unidad="kEUR/año"))
    t = pd.DataFrame(filas)
    b = t[(t.ipc == 1.0)]
    p50 = b[(b.anio == 2050)].set_index("perdidas").p_techo
    c30 = b[(b.anio == 2030) & (b.tasa_tercero == RATE_NET)].iloc[0]
    for txt, mio, ref_v, tol in (("2050 p* con pérdidas", p50[True], 38.25, 0.06),
                                 ("2050 p* sin pérdidas", p50[False], 50.99, 0.06),
                                 ("2030 techo", c30.techo_keur, 46.07, 0.06),
                                 ("2030 coste del tercero", c30.coste_tercero_keur, 21.36, 0.06),
                                 ("2030 m máximo", c30.m_max_pct, 53.6, 0.6)):
        msgs.append(f"{txt}: {mio} vs {ref_v} (referencia 17-11, con poda, € de 2025) → {'OK' if abs(mio - ref_v) <= tol else 'NO CUADRA'}")
    return t, msgs


def b15(costes: pd.DataFrame, tp: pd.DataFrame) -> pd.DataFrame:
    """B15: precio techo en €/MW·año y €/MWh entregado; arbitraje con factor de captura (70–85 %).

    2030: techo (k€/año) / P instalada del híbrido con arbitraje, y / MWh descargados al año.
          Coste neto del tercero y m_max con el ahorro por arbitraje × factor de captura.
          Baterías con arbitraje (sin refuerzo): coste_anual_red + factor × arbitraje.
    2050: (C_ref − C_hyb,0) / potencia máxima de reducción (MW), además del €/MWh.
    """
    filas = []
    d = R / "2030" / "baterias_hibrido_arbitraje_2030_anual"
    p_mw = sum(x["p_n_mw"] for x in json.loads((d / "summary.json").read_text())["installed"] if x.get("installed", 1))
    e_mwh = float(pd.read_parquet(d / "bess_operation.parquet").p_discharge_mw.sum())
    assert p_mw > 0 and e_mwh > 0
    t30 = tp[(tp.anio == 2030) & (tp.ipc == 1.0) & (tp.tasa_tercero == RATE_NET)].iloc[0]
    techo = t30.techo_keur * 1e3
    hyb = _partes(costes, "2030", "baterias_hibrido_arbitraje", True)
    h = hyb["r"]
    bat = costes[(costes.anio == "2030_anual") & (costes.clave == "baterias")].iloc[0]
    for fc in (1.0, 0.85, 0.70):
        for r_t in (RATE_NET, 0.10):
            coste_t = (hyb["capex_bat"] * crf(r_t, LIFE_BAT) + hyb["om_bat"] + float(h.degradacion_eur_anio)
                       + fc * float(h.arbitraje_eur_anio))
            filas.append(dict(anio=2030, factor_captura=fc, tasa_tercero=r_t, P_mw=round(p_mw, 3),
                              E_descargada_mwh=round(e_mwh, 1), techo_keur=round(techo / 1e3, 2),
                              techo_eur_mw_anio=round(techo / p_mw, 0), techo_eur_mwh=round(techo / e_mwh, 1),
                              coste_tercero_keur=round(coste_t / 1e3, 2), m_max_pct=round(100 * (1 - coste_t / techo), 1),
                              baterias_arbitraje_coste_neto_keur=round((float(bat.coste_anual_red_eur_anio)
                                                                         + fc * float(bat.arbitraje_eur_anio)) / 1e3, 2)))
    op = pd.read_parquet(R / "2050" / "flex_hibrido_2050_anual_p25" / "bess_operation.parquet")
    pflex = float(op.groupby("time").p_flex_mw.sum().abs().max()) if "time" in op else float(op.p_flex_mw.abs().max())
    t50 = tp[(tp.anio == 2050) & (tp.ipc == 1.0) & (tp.perdidas)].iloc[0]
    ahorro = (t50.C_ref_keur - t50.C_hyb0_keur) * 1e3
    filas.append(dict(anio=2050, factor_captura=np.nan, tasa_tercero=np.nan, P_mw=round(pflex, 3),
                      E_descargada_mwh=t50.Q_mwh, techo_keur=round(ahorro / 1e3, 2),
                      techo_eur_mw_anio=round(ahorro / pflex, 0), techo_eur_mwh=t50.p_techo))
    return pd.DataFrame(filas)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ipc", type=_ipc_retirado, default=None, help="retirado: los costes ya están en € de 2025")
    a = ap.parse_args()
    costes = pd.read_csv(R / "comparacion_anual" / "costes.csv", index_col=False)
    meta = dict(commit=commit(), fecha=datetime.now().isoformat(timespec="seconds"),
                precio="price_eur_mwh de baterias_<a>_anual/profiles.parquet (mercado)", ipc=a.ipc,
                tasa_red=RATE_NET, vida_red=LIFE_NET, vida_bat=LIFE_BAT)

    print("== Comprobación B14 (casos base frente a costes.csv)")
    m14 = comprobar_b14(costes)
    print("\n".join(m14))
    t14 = b14()
    out = R / "revision" / "B14"; out.mkdir(parents=True, exist_ok=True)
    t14.to_csv(out / "perdidas_sensibilidades.csv", index=False)
    (out / "perdidas_sensibilidades.json").write_text(json.dumps({**meta, "comprobacion": m14}, indent=2, ensure_ascii=False))
    print("\n== B14: Δ pérdidas por caso (k€/año, negativo = ahorro)")
    print(t14.drop(columns=["fuente"]).to_string(index=False))

    print("\n== Comprobación B8 (reconstrucción de coste_anual_red_eur_anio)")
    t8, m8 = b8(costes, a.ipc)
    print("\n".join(m8))
    out = R / "revision" / "B8"; out.mkdir(parents=True, exist_ok=True)
    t8.to_csv(out / "costes_ipc_tasa.csv", index=False)
    (out / "costes_ipc_tasa.json").write_text(json.dumps({**meta, "comprobacion": m8}, indent=2, ensure_ascii=False))
    print("\n== B8: coste anual de red (k€/año)" + "  [€ de 2025]")
    print(t8.to_string(index=False))

    print("\n== Comprobación del precio techo (€ de 2025, referencia 16-11)")
    tp, mp = precio_techo(costes, a.ipc)
    print("\n".join(mp))
    tp.to_csv(out / "precio_techo.csv", index=False)
    (out / "precio_techo.json").write_text(json.dumps({**meta, "comprobacion": mp}, indent=2, ensure_ascii=False))
    print("\n== B8: precio techo con IPC y tasa del tercero")
    print(tp.to_string(index=False))
    if any("NO CUADRA" in m for m in mp):
        raise SystemExit("Precio techo: la reconstrucción no reproduce la referencia del 16-11; revisar definiciones.")

    t15 = b15(costes, tp)
    out15 = R / "revision" / "B15"; out15.mkdir(parents=True, exist_ok=True)
    t15.to_csv(out15 / "precio_techo_unidades.csv", index=False)
    (out15 / "precio_techo_unidades.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print("\n== B15: precio techo en €/MW·año y €/MWh; arbitraje con factor de captura")
    print(t15.to_string(index=False))


if __name__ == "__main__":
    main()
