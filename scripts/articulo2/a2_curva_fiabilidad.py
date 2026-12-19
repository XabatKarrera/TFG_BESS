"""Artículo 2 · revisión EPSR (2.ª ronda): años de aplazamiento frente a la fiabilidad que exige la distribuidora.

Lee los sorteos de a2_trayectoria_v2.py (sin repetir nada) y, para cada nivel de exigencia p_min = 0,70…0,95,
aplica la regla de decisión con dos criterios de cobertura del año:
    estricto   : se entrega la necesidad en TODOS los eventos del año
    tolerante  : falla como mucho UN evento (un fallo puntual deja la línea en ≈ 82 %, no la daña)
Salida: results/articulo2/curva_fiabilidad_<caso>.csv (T_plan, años de aplazamiento, m_VAN, m neta con 2 zonas).
Segundos. Uso (por defecto, el caso central):
    python scripts/articulo2/a2_curva_fiabilidad.py
    python scripts/articulo2/a2_curva_fiabilidad.py --casos tray2_ac tray2_ac_th1_agrresve_uno
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2_trayectoria_v2 as V2  # noqa: E402

OUT = Path("results/articulo2")
P_MIN = np.round(np.arange(0.70, 0.951, 0.05), 2)


def sin_necesidad(L: pd.DataFrame) -> pd.Series:
    """P(ningún año <= t con necesidad), sobre los sorteos (V no depende de batería ni regla)."""
    g = L[(L.con_bateria == L.con_bateria.iloc[0]) & (L.regla == L.regla.iloc[0])]
    v = g.pivot(index="sorteo", columns="anio", values="V_mw").fillna(0.0) > 1e-6
    return (~v.cummax(axis=1)).mean()


def t0_sin_mercado(sin: pd.Series, p: float) -> int:
    """Último año en que la distribuidora sin mercado no necesita aún el refuerzo con fiabilidad p."""
    ok = (sin >= max(p, 1e-9)).cumprod().astype(bool)
    return int(sin.index[ok.values].max()) if ok.any() else V2.A0 - 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", nargs="+", default=["tray2_ac"])
    a = ap.parse_args()
    R = pd.read_csv(OUT / "reserva_van.csv").set_index("anio").reserva_keur
    pd.set_option("display.width", 220)
    for caso in a.casos:
        R = pd.read_csv(OUT / ("reserva_z2.csv" if caso.startswith("tray2_z2") else "reserva_van.csv")).set_index("anio").reserva_keur
        L = pd.read_csv(OUT / f"{caso}_sorteos.csv")
        if "cubre_tol" not in L or "cubre_estricto" not in L:
            sys.exit(f"{caso}: no tiene la columna cubre_tol; vuelve a correr a2_trayectoria_v2.py con la versión nueva")
        filas = []
        for crit, col in (("estricto", "cubre_estricto"), ("ventana", "cubre"), ("tolerante_1_evento", "cubre_tol")):
            for p in P_MIN:
                r = V2.regla(L, R, float(p), col)
                r = r[r.criterio == "marginal"].assign(criterio_cobertura=crit, p_min=p)
                filas.append(r)
        df = pd.concat(filas)
        sin = sin_necesidad(L)
        print(f"{caso} · P(sin necesidad hasta t):", " ".join(f"{t}:{x:.3f}" for t, x in sin.items()))
        df["T0"] = df.p_min.map(lambda p: t0_sin_mercado(sin, float(p)))
        df["anios_aplazamiento"] = (df.T_plan - df.T0).clip(lower=0)
        cols = ["criterio_cobertura", "p_min", "con_bateria", "regla", "T0", "T_plan", "anios_aplazamiento",
                "p_falla_antes", "m_van_med", "m_neta_2z"]
        df[cols].round(3).to_csv(OUT / f"curva_fiabilidad_{caso}.csv", index=False)
        print(f"\n=== {caso}")
        piv = df[(~df.con_bateria) & (df.regla == "pay_as_bid")].pivot_table(
            index="p_min", columns="criterio_cobertura", values=["anios_aplazamiento", "m_van_med"])
        print(piv.round(3).to_string())
        print(f"Escrito {OUT / f'curva_fiabilidad_{caso}.csv'}")


if __name__ == "__main__":
    main()
