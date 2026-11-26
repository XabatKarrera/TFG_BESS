"""B3, variante viable: coste anual del híbrido parcial de la red repartida 2050.

Reutiliza `comparacion` (mismas fórmulas que la Tabla 3) con tres escenarios: sin actuar, refuerzo
y el híbrido parcial. `cost_table` solo carga los trafos de la repotenciación en los híbridos, así
que aquí se añaden las líneas 12-13 y 13-14, con su capex y O&M de `acciones.csv` (refuerzo podado).
Salida en results/comparacion_anual_rep_parcial/ (no pisa comparacion_anual_rep).

Uso (raíz del repo):  python scripts/revision/b3_parcial_coste.py
"""
from __future__ import annotations

import pandas as pd

from bess_research.comparacion import datos as D
from bess_research.comparacion import valoracion as V
from bess_research.config import results_dir
from bess_research.costes import annualized_cost

ANIO = "2050_anual_rep"
LINEAS = ("Line 12-13", "Line 13-14")


def coste_lineas(acts: pd.DataFrame, rate: float, life: float, lineas=LINEAS) -> tuple[float, float, float]:
    """(capex, anualidad + O&M) de las líneas indicadas; error si falta alguna."""
    sel = acts[acts.nombre.isin(lineas)]
    if len(sel) != len(lineas):
        raise ValueError(f"acciones.csv no tiene exactamente {lineas}: {sel.nombre.tolist()}")
    capex, om = float(sel.capex_eur.sum()), float(sel.om_eur_year.sum())
    return capex, annualized_cost(capex, 0.0, rate, life) + om, om


def main() -> pd.DataFrame:
    D.OUT = D.RESULTS / "comparacion_anual_rep_parcial"
    D.SCENARIOS[:] = [s for s in D.SCENARIOS if s[0] in ("sin_actuar", "refuerzo")] + [
        ("flex_hibrido", "Híbrido parcial", "flex_hibrido_{y}_p25_alim2_parcial")]
    runs = D.run_scenarios(ANIO)
    c = V.cost_table(ANIO, runs).set_index("clave")
    sc = runs["sin_actuar"]["sc"]
    acts = pd.read_csv(results_dir(f"sin_actuar_{ANIO}", D.RESULTS) / "repotenciacion" / "acciones.csv")
    capex, extra, _ = coste_lineas(acts, sc["costs"]["discount_rate"], sc["reinforcement"]["lifetime_years"])
    c.loc["flex_hibrido", "inversion_eur"] += capex
    c.loc["flex_hibrido", "coste_anual_red_eur_anio"] += extra
    c["frente_a_refuerzo_pct"] = 100 * (c.coste_anual_red_eur_anio / c.loc["refuerzo", "coste_anual_red_eur_anio"] - 1)
    D.OUT.mkdir(parents=True, exist_ok=True)
    c.to_csv(D.OUT / "costes.csv")
    cols = ["inversion_eur", "flexibilidad_mwh_anio", "flexibilidad_eur_anio", "delta_perdidas_eur_anio",
            "coste_anual_red_eur_anio", "frente_a_refuerzo_pct", "carga_max_pct", "horas_elemento_con_violacion"]
    print(c[cols].round(1).to_string())
    print("detalle híbrido:", c.loc["flex_hibrido", "detalle"], "+ líneas", LINEAS, f"(anualidad + O&M {extra/1e3:.1f} k€/año)")
    return c


if __name__ == "__main__":
    main()
