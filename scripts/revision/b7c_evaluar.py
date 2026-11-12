"""B7(c): cota de coste de los subconjuntos candidatos con las pérdidas AC de su red parcial.

Uso (raíz del repo):  python scripts/revision/b7c_evaluar.py   (después de b7c_redes.py y diagnostico)
Salida: results/revision/B7/subconjuntos_evaluados.csv (+ .json).

Coste del subconjunto S (k€/año, con Δ pérdidas, como la Tabla 3):
  refuerzo(S) + alivio(S) + Δpérdidas(S)
  - Δpérdidas(S) >= Δpérdidas de la red parcial S sin alivio (diagnóstico AC, precio horario de
    mercado) + reducción extra de pérdidas por el alivio, la del plan conocido (Δpérdidas del
    híbrido − Δpérdidas de su red sin alivio) escalada con la cota de alivio de S (primer orden).
    Supuesto declarado: por MWh aliviado, el alivio no reduce pérdidas más que en el plan conocido.
  - alivio(S): la cota de b7c_subconjuntos.py (2050: 25 €/MWh × máx. exceso de los elementos fuera
    de S; 2030: batería mínima por sequent-peak).
Dominado si la cota > coste del plan conocido (costes.csv).
"""
from __future__ import annotations

import importlib.util
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

R = Path("results")
spec = importlib.util.spec_from_file_location("b7c", Path(__file__).with_name("b7c_subconjuntos.py"))
b7c = importlib.util.module_from_spec(spec); spec.loader.exec_module(b7c)
PLAN = {"2030": ("baterias_hibrido", "b7c_2030_T01"), "2050": ("flex_hibrido", "b7c_2050_T01_T012")}
# Redes parciales que ya existen con otro nombre (diagnósticos de B14)
ALIAS = {"b7c_2030_L23_T01": "refuerzo_2030_anual_B10"}


def slug(nombres: str) -> str:
    return "_".join(x.strip().replace("Line ", "L").replace("Trafo ", "T").replace("-", "")
                    for x in sorted(nombres.split(" + ")))


def precio(anio: str) -> np.ndarray:
    f = R / anio / f"baterias_{anio}_anual" / "profiles.parquet"
    if not f.exists():
        f = R / "2030" / "baterias_2030_anual" / "profiles.parquet"
    return pd.read_parquet(f).price_eur_mwh.to_numpy()


def main() -> None:
    costes = pd.read_csv(R / "comparacion_anual" / "costes.csv", index_col=False)
    filas, meta = [], dict(commit=b7c.commit(), fecha=datetime.now().isoformat(timespec="seconds"))
    for anio in ("2030", "2050"):
        p = precio(anio)
        ref = pd.read_csv(R / "comparacion_anual" / f"{anio}_anual" / "sin_actuar" / "horas.csv").perdidas_mw.to_numpy()

        def dperd(nombre: str) -> float:
            nombre = ALIAS.get(nombre, nombre)
            x = pd.read_csv(R / anio / "sensibilidades" / nombre / "diagnostico" / "horas.csv").perdidas_mw.to_numpy()
            return float((p * (x - ref)).sum())

        clave, red_plan = PLAN[anio]
        fila_plan = costes[(costes.anio == f"{anio}_anual") & (costes.clave == clave)].iloc[0]
        mejor = float(fila_plan.coste_anual_red_eur_anio)
        extra = float(fila_plan.delta_perdidas_eur_anio) - dperd(red_plan)
        meta[f"{anio}_mejor_keur"] = round(mejor / 1e3, 2)
        meta[f"{anio}_perdidas_extra_alivio_keur"] = round(extra / 1e3, 2)
        t, _ = b7c.analizar(anio)
        alivio_plan = float(t[t.es_plan_conocido].cota_alivio_keur.iloc[0]) * 1e3
        for r in t[t.estado == "candidato"].itertuples():
            nombre = f"b7c_{anio}_{slug(r.reforzados)}"
            if not (R / anio / "sensibilidades" / ALIAS.get(nombre, nombre) / "diagnostico" / "horas.csv").exists():
                filas.append(dict(anio=anio, reforzados=r.reforzados, estado="sin diagnóstico")); continue
            dl = dperd(nombre)
            alivio = r.cota_alivio_keur * 1e3
            # La reducción extra de pérdidas por el alivio se escala con su cantidad (primer orden)
            ex = extra * (alivio / alivio_plan) if alivio_plan > 0 else 0.0
            cota = r.refuerzo_keur * 1e3 + alivio + dl + ex
            filas.append(dict(anio=anio, reforzados=r.reforzados, refuerzo_keur=r.refuerzo_keur,
                              cota_alivio_keur=r.cota_alivio_keur, dperdidas_red_keur=round(dl / 1e3, 2),
                              perdidas_extra_alivio_keur=round(ex / 1e3, 2),
                              cota_keur=round(cota / 1e3, 2), mejor_keur=round(mejor / 1e3, 2),
                              diferencia_pct=round(100 * (cota - mejor) / mejor, 1),
                              estado="plan conocido" if r.es_plan_conocido else ("dominado" if cota > mejor + 1 else "necesita MILP")))
    out = R / "revision" / "B7"
    pd.DataFrame(filas).to_csv(out / "subconjuntos_evaluados.csv", index=False)
    (out / "subconjuntos_evaluados.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    pd.set_option("display.width", 250)
    print(json.dumps(meta, indent=2, ensure_ascii=False))
    print(pd.DataFrame(filas).to_string(index=False))


if __name__ == "__main__":
    main()
