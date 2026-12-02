"""B3, variante viable (respuesta de Txisko, 26-11-2026): híbrido parcial en la red repartida de 2050.

Red: `cigre_mv_2050_rep_solo_trafos` (trafos reforzados, líneas como sin actuar) con las líneas
12-13 y 13-14 copiadas de `cigre_mv_2050_rep_refuerzo` (las que el refuerzo podado sí refuerza).
Flexibilidad y candidatos de batería: solo nudos 3–11 (alimentador 1).

Uso (raíz del repo):  python scripts/revision/b3_parcial.py
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd

TRAFOS = Path("networks/2050/cigre_mv_2050_rep_solo_trafos")
REFUERZO = Path("networks/2050/cigre_mv_2050_rep_refuerzo")
SALIDA = Path("networks/2050/cigre_mv_2050_rep_parcial")
LINEAS = ("Line 12-13", "Line 13-14")
NUDOS_ALIM1 = list(range(3, 12))
YAML = Path("config/scenarios/2050/sensibilidades/flex_hibrido_2050_anual_rep_p25_alim2_parcial.yaml")


def preparar_red(trafos: Path, refuerzo: Path, salida: Path, lineas=LINEAS) -> pd.DataFrame:
    """Copia `trafos` en `salida` y sustituye las filas de `lineas` por las de `refuerzo`."""
    if salida.exists():
        shutil.rmtree(salida)
    shutil.copytree(trafos, salida)
    base = pd.read_csv(trafos / "line.csv")
    ref = pd.read_csv(refuerzo / "line.csv")
    if list(base.columns) != list(ref.columns):
        raise ValueError("line.csv de las dos redes con columnas distintas")
    for nombre in lineas:
        i, j = base.index[base.name == nombre], ref.index[ref.name == nombre]
        if len(i) != 1 or len(j) != 1:
            raise ValueError(f"{nombre}: no aparece una sola vez en las dos redes")
        base.loc[i[0]] = ref.loc[j[0]].values
    base.to_csv(salida / "line.csv", index=False)
    return base


def escribir_yaml(f: Path = YAML, red: Path = SALIDA, nudos=NUDOS_ALIM1) -> str:
    texto = (
        "# B3, variante viable (Txisko 26-11): red repartida 2050 con trafos reforzados y líneas 12-13 y 13-14\n"
        "# reforzadas como en el refuerzo podado; reducción de demanda a 25 €/MWh solo en el alimentador 1.\n"
        "hereda: flex_hibrido_2050_anual_rep_p25\n"
        "scenario:\n  name: flex_hibrido_2050_anual_rep_p25_alim2_parcial\n"
        f"network:\n  folder: {red.as_posix()}\n"
        f"battery:\n  candidate_buses: {nudos}\n"
        f"flexibility:\n  buses: {nudos}\n"
    )
    f.write_text(texto, encoding="utf-8")
    return texto


if __name__ == "__main__":
    red = preparar_red(TRAFOS, REFUERZO, SALIDA)
    print(red[red.name.isin(LINEAS)][["name", "std_type", "max_i_ka"]].to_string(index=False))
    print(escribir_yaml())
