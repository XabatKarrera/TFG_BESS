"""Fase 6 (revisión EPSR): coherencia de las cifras de cambios_overleaf.md con los resultados guardados.

Uso (raíz del repo):  python scripts/revision/coherencia.py
Cada entrada del registro es una cifra que aparece en el texto propuesto: se recalcula desde
results/ y se compara con el valor escrito (tolerancia absoluta). Sale con código 1 si alguna falla.
Si cambia un resultado, se corrige el texto y aquí el valor esperado, nunca al revés sin revisar el texto.
Las cifras que dependen de un resultado que aún no existe salen como «falta» (no cuentan como fallo).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

R = Path("results")
RV = R / "revision"


def csv(p, **filtros):
    df = pd.read_csv(RV / p) if not str(p).startswith("results") else pd.read_csv(p)
    for k, v in filtros.items():
        df = df[df[k] == v]
    if len(df) != 1:
        raise LookupError(f"{p} {filtros}: {len(df)} filas")
    return df.iloc[0]


def it1(nombre: str, col: str):
    f = next(R.glob(f"20*/**/{nombre}/iterations.csv"))
    return pd.read_csv(f).iloc[0][col]


def t3(anio: str, clave: str) -> float:
    """Coste anual de red (k€/año, con Δ pérdidas) de la Tabla 3, de comparacion_anual/costes.csv."""
    c = pd.read_csv(R / "comparacion_anual" / "costes.csv")
    return float(c[(c.anio == f"{anio}_anual") & (c.clave == clave)].coste_anual_red_eur_anio.iloc[0]) / 1e3


# (ID, descripción, función, valor en el texto, tolerancia)
REGISTRO = [
    ("T3", "2030 refuerzo (k€/año)", lambda: t3("2030", "refuerzo"), 107.9, 0.06),
    ("T3", "2030 baterías precio plano", lambda: t3("2030", "baterias_plano"), 255.7, 0.06),
    ("T3", "2030 baterías con arbitraje", lambda: t3("2030", "baterias"), 357.0, 0.06),
    ("T3", "2030 híbrido", lambda: t3("2030", "baterias_hibrido"), 92.5, 0.06),
    ("T3", "2050 refuerzo", lambda: t3("2050", "refuerzo"), 240.5, 0.06),
    ("T3", "2050 flexibilidad + trafos", lambda: t3("2050", "flex_hibrido"), 217.2, 0.06),
    ("B14", "refuerzo 2030 B10 con Δ pérdidas (k€/año)", lambda: csv("B14/perdidas_sensibilidades.csv", caso="refuerzo_2030_anual_B10").coste_con_perdidas_keur, 62.8, 0.06),
    ("B14", "refuerzo 2030 B25 con Δ pérdidas", lambda: csv("B14/perdidas_sensibilidades.csv", caso="refuerzo_2030_anual_B25").coste_con_perdidas_keur, 62.8, 0.06),
    ("B14", "refuerzo 2050 B10 con Δ pérdidas", lambda: csv("B14/perdidas_sensibilidades.csv", caso="refuerzo_2050_anual_B10").coste_con_perdidas_keur, 240.5, 0.06),
    ("B14", "refuerzo 2050 ci160 con Δ pérdidas", lambda: csv("B14/perdidas_sensibilidades.csv", caso="refuerzo_2050_anual_ci160").coste_con_perdidas_keur, 241.2, 0.06),
    ("B8", "híbrido 2030 con tasa del tercero 10 %", lambda: csv("B8/costes_ipc_tasa.csv", anio="2030_anual", clave="baterias_hibrido").r10_keur, 98.0, 0.06),
    ("B8", "p* 2050 con pérdidas (€/MWh)", lambda: csv("B8/precio_techo.csv", anio=2050, ipc=1.0, perdidas=True).p_techo, 38.25, 0.06),
    ("B8", "m máx. 2030 al 6,58 % (%)", lambda: csv("B8/precio_techo.csv", anio=2030, ipc=1.0, tasa_tercero=0.0658).m_max_pct, 53.6, 0.06),
    ("B8", "m máx. 2030 al 10 % (%)", lambda: csv("B8/precio_techo.csv", anio=2030, ipc=1.0, tasa_tercero=0.1).m_max_pct, 41.6, 0.06),
    ("B15", "techo 2030 (€/MW·año)", lambda: csv("B15/precio_techo_unidades.csv", anio=2030, factor_captura=1.0, tasa_tercero=0.0658).techo_eur_mw_anio, 195212, 1),
    ("B15", "techo 2030 (€/MWh descargado)", lambda: csv("B15/precio_techo_unidades.csv", anio=2030, factor_captura=1.0, tasa_tercero=0.0658).techo_eur_mwh, 291.0, 0.06),
    ("B15", "techo 2050 (€/MW·año)", lambda: csv("B15/precio_techo_unidades.csv", anio=2050).techo_eur_mw_anio, 25520, 1),
    ("B15", "m máx. con captura 70 % y tasa 10 %", lambda: csv("B15/precio_techo_unidades.csv", anio=2030, factor_captura=0.7, tasa_tercero=0.1).m_max_pct, 32.8, 0.06),
    ("B15", "baterías con arbitraje, captura 70 % (k€/año)", lambda: csv("B15/precio_techo_unidades.csv", anio=2030, factor_captura=0.7, tasa_tercero=0.0658).baterias_arbitraje_coste_neto_keur, 188.0, 0.06),
    ("B12", "casos factibles en AC", lambda: json.loads((RV / "B12/convergencia.json").read_text())["factibles_ac"], 25, 0),
    ("B12", "error lineal máx. de los factibles (pu)", lambda: json.loads((RV / "B12/convergencia.json").read_text())["err_lineal_max_factibles_pu"], 0.021, 0.0006),
    ("B7b", "arbitraje 2030 sin margen, it. 1: violaciones AC", lambda: it1("baterias_2030_anual_sin_margen", "ac_violations"), 1483, 0),
    ("B7b", "arbitraje 2030 sin margen, it. 1: carga AC (%)", lambda: it1("baterias_2030_anual_sin_margen", "ac_max_loading_pct"), 82.9, 0.06),
    ("B7b", "plano 2030 sin margen, it. 1: violaciones AC", lambda: it1("baterias_plano_2030_anual_sin_margen", "ac_violations"), 26, 0),
    ("B7a", "rd24 en 8760 h: violaciones AC", lambda: csv("B7/dias_rep.csv", caso="baterias_plano_2030_anual_rd24").anual_violaciones_ac, 26, 0),
    ("B7a", "rd24 en 8760 h: carga AC máx. (%)", lambda: csv("B7/dias_rep.csv", caso="baterias_plano_2030_anual_rd24").anual_carga_ac_max, 85.8, 0.06),
    ("B7a", "rd8 en 8760 h: violaciones AC", lambda: csv("B7/dias_rep.csv", caso="baterias_plano_2030_anual_rd8").anual_violaciones_ac, 15, 0),
    ("B7c", "2030: margen mínimo de las alternativas evaluadas (%)", lambda: float(pd.read_csv(R / "revision" / "B7" / "subconjuntos_evaluados.csv").query("anio == 2030 and estado == 'dominado'").diferencia_pct.min()), 27.0, 0.06),
    ("B7c", "2050: margen mínimo de las alternativas evaluadas (%)", lambda: float(pd.read_csv(R / "revision" / "B7" / "subconjuntos_evaluados.csv").query("anio == 2050 and estado == 'dominado'").diferencia_pct.min()), 7.4, 0.06),
    ("B11", "flexible n10 0,75 MW: híbrido", lambda: csv("B11/curvas.csv", nudo=10, acceso="flexible", mw=0.75).hibrido_keur, 107.0, 0.06),
    ("B11", "flexible n10 0,75 MW: refuerzo", lambda: csv("B11/curvas.csv", nudo=10, acceso="flexible", mw=0.75).refuerzo_keur, 144.5, 0.06),
    ("B11", "flexible n10 1,00 MW: híbrido", lambda: csv("B11/curvas.csv", nudo=10, acceso="flexible", mw=1.0).hibrido_keur, 165.4, 0.06),
    ("B11", "firme n5 0,25 MW: híbrido", lambda: csv("B11/curvas.csv", nudo=5, acceso="firme", mw=0.25).hibrido_keur, 126.3, 0.06),
    ("B11", "firme n5 0,25 MW: refuerzo", lambda: csv("B11/curvas.csv", nudo=5, acceso="firme", mw=0.25).refuerzo_keur, 141.4, 0.06),
    ("B4", "N-1 2030 refuerzo sin T0-1: T0-12 (%)", lambda: csv("B4/n1.csv", anio=2030, plan="refuerzo", variante="acoplador", fuera="Trafo 0-1", elemento="Trafo 0-12").carga_max_pct, 168.0, 0.06),
    ("B4", "N-1 2050 refuerzo sin T0-1: T0-12 (%)", lambda: csv("B4/n1.csv", anio=2050, plan="refuerzo", variante="acoplador", fuera="Trafo 0-1", elemento="Trafo 0-12").carga_max_pct, 141.0, 0.06),
    ("B6", "VAN (a) reforzar ya (k€)", lambda: csv("B6/van.csv", estrategia="a_reforzar_ya").van_keur, 3503.5, 0.06),
    ("B6", "VAN (b) por etapas (k€)", lambda: csv("B6/van.csv", estrategia="b_por_etapas").van_keur, 2740.0, 0.06),
    ("B6", "VAN (c) híbrido con batería (k€)", lambda: csv("B6/van.csv", estrategia="c_hibrido_bateria").van_keur, 2871.6, 0.06),
    ("B6", "VAN (d) híbrido con flexibilidad (k€)", lambda: csv("B6/van.csv", estrategia="d_hibrido_flex").van_keur, 2115.4, 0.06),
    ("B6", "(d) a 150 €/MWh frente a (b) (k€)", lambda: csv("B6/sensibilidad.csv", caso="d_flex_150_eur_mwh").frente_a_b_keur, -467.1, 0.06),
    ("B6", "VAN (e) flexibilidad social 14 % (k€)", lambda: csv("B6/van.csv", estrategia="e_flex_social").van_keur, 2470.9, 0.06),
    ("B6", "VAN (e7) flexibilidad social 7 % (k€)", lambda: csv("B6/van.csv", estrategia="e_flex_social_7").van_keur, 2702.9, 0.06),
    ("R1-5", "L2-3: horas > 80 % con Q ajustada", lambda: csv("R1-5/reactiva.csv", elemento="Line 2-3").horas_sobre_80_ajustada, 16, 0),
    ("R1-5", "L2-3: exceso máx. (pp)", lambda: csv("R1-5/reactiva.csv", elemento="Line 2-3").exceso_max_ajustado_pp, 0.42, 0.006),
]


def main() -> None:
    malos = 0
    filas = []
    for idb, desc, f, esperado, tol in REGISTRO:
        try:
            v = float(f())
            ok = abs(v - esperado) <= tol
            estado = "OK" if ok else "NO COINCIDE"
            malos += 0 if ok else 1
        except (FileNotFoundError, StopIteration, LookupError, KeyError) as e:
            v, estado = float("nan"), f"falta ({type(e).__name__})"
        filas.append(dict(id=idb, cifra=desc, texto=esperado, calculado=round(v, 4), estado=estado))
    t = pd.DataFrame(filas)
    pd.set_option("display.width", 200); pd.set_option("display.max_colwidth", 60)
    print(t.to_string(index=False))
    print(f"\n{len(t) - malos - t.estado.str.startswith('falta').sum()} OK, {malos} no coinciden, "
          f"{t.estado.str.startswith('falta').sum()} sin resultado")
    sys.exit(1 if malos else 0)


if __name__ == "__main__":
    main()
