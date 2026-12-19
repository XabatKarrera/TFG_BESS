"""Artículo 2 · cuánto vale el aplazamiento que consigue el mercado local (a partir de a2_trayectoria.py).

Para cada sorteo, regla de pago y caso (con / sin batería):
  · años aplazados: años consecutivos desde 2029 en los que la subasta cubre la necesidad; el primer año
    que no la cubre se refuerza la línea y se acaba la trayectoria;
  · ahorro de la distribuidora y los consumidores: Σ (R(t) − pago(t)) / (1 + r)^(t − 2026) en esos años
    (R(t) es el valor de aplazar ese año: reserva_van.csv);
  · cobrado por los proveedores: Σ pago(t) descontado;
  · reparto: m_VAN = ahorro / Σ R(t) descontado (el m de toda la trayectoria).
Mismo año base y tasa que B6 (van.json). Ligero (segundos). Uso desde la raíz del repo:
    nice -n 19 python scripts/articulo2/a2_valor_aplazamiento.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- parámetros
SORTEOS = Path("results/articulo2/trayectoria_sorteos.csv")
RESERVA = Path("results/articulo2/reserva_van.csv")
VAN_JSON = Path("results/revision/B6/van.json")
ANIO_BASE = 2026
SALIDA = Path("results/articulo2/valor_aplazamiento.csv")


def main() -> None:
    global SORTEOS, SALIDA
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--sufijo", default="", help="sufijo de a2_trayectoria.py, p. ej. _agrresve_uno")
    suf = ap.parse_args().sufijo
    if suf:
        SORTEOS, SALIDA = (x.with_name(x.stem + suf + x.suffix) for x in (SORTEOS, SALIDA))
    r = float(json.loads(VAN_JSON.read_text())["tasa"])
    R = pd.read_csv(RESERVA).set_index("anio").reserva_keur
    L = pd.read_csv(SORTEOS).sort_values("anio")
    filas = []
    for (s, cb, regla), G in L.groupby(["sorteo", "con_bateria", "regla"]):
        anos, ahorro, cobro, valor = 0, 0.0, 0.0, 0.0
        for g in G.itertuples():
            if not g.resuelve:
                break
            f = (1 + r) ** -(g.anio - ANIO_BASE)
            anos += 1
            valor += R.loc[g.anio] * f
            cobro += g.pago_keur * f
            ahorro += (R.loc[g.anio] - g.pago_keur) * f
        filas.append({"sorteo": s, "con_bateria": cb, "regla": regla, "anos_aplazados": anos,
                      "ultimo_anio": int(G.anio.min()) + anos - 1 if anos else np.nan,
                      "valor_aplazamiento_keur": valor, "pagado_proveedores_keur": cobro,
                      "ahorro_dso_consumidores_keur": ahorro,
                      "m_van": ahorro / valor if valor > 0 else np.nan})
    D = pd.DataFrame(filas)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    D.round(3).to_csv(SALIDA, index=False)
    q = lambda x: x.quantile([0.05, 0.5, 0.95]).round(2).tolist()  # noqa: E731
    res = D.groupby(["con_bateria", "regla"]).agg(
        anos_p05_p50_p95=("anos_aplazados", q), ultimo_anio_mediana=("ultimo_anio", "median"),
        valor_mediana_keur=("valor_aplazamiento_keur", "median"),
        pagado_mediana_keur=("pagado_proveedores_keur", "median"),
        ahorro_p05_p50_p95_keur=("ahorro_dso_consumidores_keur", q),
        m_van_mediana=("m_van", "median"))
    pd.set_option("display.width", 220)
    print(f"Tasa {r:.4f}, VAN a {ANIO_BASE} (€ de 2025):")
    print(res.round(2).to_string())
    print(f"Escrito {SALIDA}")


if __name__ == "__main__":
    main()
