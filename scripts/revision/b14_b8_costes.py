"""B14 + B8 (revisión EPSR): costes de §4.4 con Δ pérdidas y sensibilidad de precios.

Uso (desde la raíz del repo):

    python scripts/revision/b14_b8_costes.py                 # B14 + B8 sin IPC (factor provisional)
    python scripts/revision/b14_b8_costes.py --ipc 1.280     # con el factor IPC dic-2015 → dic-2025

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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ipc", type=float, default=None, help="factor IPC dic-2015 → dic-2025 (p. ej. 1.280)")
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
    print("\n== B8: coste anual de red (k€/año)" + ("" if a.ipc else "  [sin IPC: falta el factor confirmado]"))
    print(t8.to_string(index=False))


if __name__ == "__main__":
    main()
