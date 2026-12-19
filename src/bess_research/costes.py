"""Costes de inversión de las soluciones de red (fases 8 a 10).

- Catálogo de cables candidatos para repotenciar líneas (``data/catalogos/cables_mt.csv``).
- Coste de repotenciar una línea y de sustituir o añadir un trafo AT/MT, con los valores
  unitarios de referencia de la Orden IET/2660/2015 (``reinforcement`` en defaults.yaml).
- Anualización con el factor de recuperación del capital, para comparar inversiones de
  vida útil distinta (red: 40 años; baterías: 15 años).

Justificación de cada valor: decisiones D11 a D15 de docs/hipotesis_escenarios.md.
"""

from __future__ import annotations

import pandas as pd
import pandapower as pp

from .config import PROJECT_ROOT

CABLE_COLUMNS = ["nombre", "seccion_mm2", "r_ohm_per_km", "x_ohm_per_km", "c_nf_per_km",
                 "max_i_ka", "capex_eur_per_km", "om_eur_per_km_year", "codigo_ti"]


def crf(rate: float, years: float) -> float:
    """Factor de recuperación del capital: anualidad constante que amortiza 1 € en ``years`` años."""
    if years <= 0:
        raise ValueError(f"la vida útil debe ser > 0 años (valor: {years})")
    if rate == 0:
        return 1.0 / years
    return rate / (1.0 - (1.0 + rate) ** -years)


def annualized_cost(capex_eur: float, om_eur_year: float, rate: float, years: float) -> float:
    """Coste anual equivalente (€/año) = capex · FRC + O&M anual."""
    return capex_eur * crf(rate, years) + om_eur_year


def load_cable_catalog(path=None, reinforcement: dict | None = None) -> pd.DataFrame:
    """Lee el catálogo de cables, ordenado de menor a mayor sección, y lo valida."""
    if path is None:
        path = (reinforcement or {}).get("cable_catalog", "data/catalogos/cables_mt.csv")
    full = PROJECT_ROOT / path
    if not full.is_file():
        raise FileNotFoundError(f"No existe el catálogo de cables: {full}")
    df = pd.read_csv(full)
    missing = [c for c in CABLE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{full.name}: faltan las columnas {missing}")
    numeric = [c for c in CABLE_COLUMNS if c not in ("nombre", "codigo_ti")]
    bad = df[numeric].apply(pd.to_numeric, errors="coerce")
    if bad.isna().any().any() or (bad <= 0).any().any():
        raise ValueError(f"{full.name}: todos los valores numéricos deben ser números > 0")
    df = df.sort_values("seccion_mm2").reset_index(drop=True)
    # Precios del CSV en € de 2015 (Orden IET): se pasan a € de 2025 con reinforcement.price_index.
    f = float((reinforcement or {}).get("price_index", 1.0))
    for col in ("capex_eur_per_km", "om_eur_per_km_year"):
        df[col] = df[col].astype(float) * f
    return df


def line_reinforcement_cost(length_km: float, cable: pd.Series) -> dict:
    """Coste de sustituir una línea por el cable ``cable`` (fila del catálogo) en la misma traza."""
    return {"capex_eur": float(length_km) * float(cable.capex_eur_per_km),
            "om_eur_year": float(length_km) * float(cable.om_eur_per_km_year)}


def trafo_cost(sn_mva: float, reinforcement: dict, new_position: bool = False) -> dict:
    """Coste de un trafo AT/MT de ``sn_mva``: sustitución (solo máquina) o nuevo (máquina + 2 posiciones)."""
    capex = float(sn_mva) * reinforcement["trafo_capex_eur_per_mva"]
    if new_position:
        capex += reinforcement["position_hv_eur"] + reinforcement["position_mv_eur"]
    return {"capex_eur": capex,
            "om_eur_year": float(sn_mva) * reinforcement["trafo_om_eur_per_mva_year"]}


def apply_cable(net: pp.pandapowerNet, line: int, cable: pd.Series) -> None:
    """Sustituye en ``net`` los parámetros eléctricos de la línea ``line`` por los del cable."""
    net.line.loc[line, ["r_ohm_per_km", "x_ohm_per_km", "c_nf_per_km", "max_i_ka"]] = [
        float(cable.r_ohm_per_km), float(cable.x_ohm_per_km),
        float(cable.c_nf_per_km), float(cable.max_i_ka)]
    net.line.loc[line, "std_type"] = cable.nombre
