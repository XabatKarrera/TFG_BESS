"""[P-T4] tab:4 de 2050: referencia de refuerzo (con poda) para cada cliente nuevo del híbrido de 2050.

Para cada config/scenarios/2050/capacidad/hc_flex_2050_n10_<acceso>_<p>.yaml:
  1. hc_refuerzo_2050_n10_<acceso>_<p>.yaml: sin actuar 2050 + el mismo cliente (nueva_demanda);
     repotenciación (con poda) → networks/2050/b11/<nombre>/ y acciones.csv;
  2. <nombre>_red.yaml: la red reforzada; diagnóstico → pérdidas.
  3. Coste = Σ anual_eur (acciones) + Δ pérdidas frente a sin_actuar_2050_anual (precio horario),
     como la Tabla 3 y el criterio propio del híbrido. Se compara con el híbrido de mejoras.csv.
Se salta lo que ya está hecho. Uso (raíz del repo; ~4 min por caso, sin MILP):
    python scripts/revision/tab4_2050_refuerzo.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from bess_research.config import load_scenario, results_dir
from bess_research.network import build_profiles

D = Path("config/scenarios/2050/capacidad")


def nd_yaml(nd: dict) -> str:
    return "nueva_demanda:\n" + "".join(
        f"  {k}: {repr(v) if isinstance(v, str) and k == 'patron' else v}\n".replace("'", '"') for k, v in nd.items())


def run(args: list[str]) -> None:
    print("  $", " ".join(args), flush=True)
    r = subprocess.run([sys.executable, "-m", *args], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:], sep="\n")
        raise SystemExit(f"FALLO: {' '.join(args)}")


def perdidas_eur(nombre: str, price: np.ndarray) -> float:
    h = pd.read_csv(results_dir(nombre) / "diagnostico" / "horas.csv")
    assert len(h) == len(price), f"{nombre}: {len(h)} horas frente a {len(price)} precios"
    return float((price * h.perdidas_mw.to_numpy()).sum())


def main() -> None:
    sa = load_scenario(sorted(Path("config/scenarios").rglob("sin_actuar_2050_anual.yaml"))[0])
    price = build_profiles(sa).price_eur_mwh.to_numpy()
    if not (results_dir("sin_actuar_2050_anual") / "diagnostico" / "horas.csv").exists():
        run(["bess_research.diagnostico", "--scenario", str(sorted(Path("config/scenarios").rglob("sin_actuar_2050_anual.yaml"))[0])])
    p0 = perdidas_eur("sin_actuar_2050_anual", price)
    mej = pd.read_csv("results/articulo/mejoras.csv")
    filas = []
    for f in sorted(D.glob("hc_flex_2050_n10_*.yaml")):
        nd = load_scenario(f)["nueva_demanda"]
        base = f.stem.replace("hc_flex", "hc_refuerzo")
        y1, y2 = D / f"{base}.yaml", D / f"{base}_red.yaml"
        red = Path("networks/2050/b11") / base
        y1.write_text(f"# [P-T4]: sin actuar 2050 + cliente de {f.stem}; referencia de refuerzo (con poda).\n"
                      f"hereda: sin_actuar_2050_anual\nscenario:\n  name: {base}\n{nd_yaml(nd)}", encoding="utf-8")
        y2.write_text(f"# [P-T4]: {base} con su red reforzada (pérdidas).\nhereda: {base}\nscenario:\n  name: {base}_red\n"
                      f"network:\n  folder: {red.as_posix()}\n", encoding="utf-8")
        print(f"== {base}", flush=True)
        acc_f = results_dir(base) / "repotenciacion" / "acciones.csv"
        if not acc_f.exists() or not red.exists():
            run(["bess_research.repotenciacion", "--scenario", str(y1), "--out-network", str(red)])
        if not (results_dir(f"{base}_red") / "diagnostico" / "horas.csv").exists():
            run(["bess_research.diagnostico", "--scenario", str(y2)])
        acc = pd.read_csv(acc_f)
        dl = perdidas_eur(f"{base}_red", price) - p0
        ref = float(acc.anual_eur.sum()) + dl
        h = mej[mej.escenario == f.stem]
        hib = float(h.coste_red_keur.iloc[0]) * 1e3 if len(h) else np.nan
        filas.append(dict(cliente=f"{nd['p_mw']} MW {nd['acceso']}", refuerzo_obras=", ".join(acc.nombre),
                          refuerzo_inversion_anual_keur=round(acc.anual_eur.sum() / 1e3, 1),
                          refuerzo_dperdidas_keur=round(dl / 1e3, 1), refuerzo_keur=round(ref / 1e3, 1),
                          hibrido_keur=round(hib / 1e3, 1), hibrido_frente_a_refuerzo_pct=round(100 * (hib / ref - 1), 1)))
    t = pd.DataFrame(filas)
    out = Path("results/revision/B11"); out.mkdir(parents=True, exist_ok=True)
    t.to_csv(out / "tab4_2050_refuerzo.csv", index=False)
    pd.set_option("display.width", 220); pd.set_option("display.max_colwidth", 120)
    print(t.to_string(index=False))
    print("FIN_LOTE")


if __name__ == "__main__":
    main()
