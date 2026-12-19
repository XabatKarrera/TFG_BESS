"""B11 (revisión EPSR): referencia de refuerzo para cada cliente nuevo de las curvas de conexión.

Uso (raíz del repo; ~3–5 min por caso, sin MILP):  python scripts/revision/b11_refuerzo.py
Para cada config/scenarios/2030/capacidad/hc_hibrido_2030_n<b>_<acceso>_<p>.yaml:
  1. hc_refuerzo_2030_n<b>_<acceso>_<p>.yaml: sin actuar + el mismo cliente (nueva_demanda);
     repotenciacion → networks/2030/b11/<nombre>/ y acciones.csv (coste del refuerzo).
  2. <nombre>_red.yaml: la red reforzada; diagnostico → pérdidas.
Se salta lo que ya está hecho (se puede relanzar).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from bess_research.config import load_scenario, results_dir

D = Path("config/scenarios/2030/capacidad")


def nd_yaml(nd: dict) -> str:
    return "nueva_demanda:\n" + "".join(
        f"  {k}: {repr(v) if isinstance(v, str) and k == 'patron' else v}\n".replace("'", '"') for k, v in nd.items())


def run(args: list[str]) -> None:
    print("  $", " ".join(args), flush=True)
    r = subprocess.run([sys.executable, "-m", *args], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:], sep="\n")
        raise SystemExit(f"FALLO: {' '.join(args)}")


def main() -> None:
    for f in sorted(D.glob("hc_hibrido_2030_n*_*_?p??.yaml")):
        nd = load_scenario(f)["nueva_demanda"]
        base = f.stem.replace("hc_hibrido", "hc_refuerzo")
        y1, y2 = D / f"{base}.yaml", D / f"{base}_red.yaml"
        red = Path("networks/2030/b11") / base
        y1.write_text(f"# B11: sin actuar 2030 + cliente de {f.stem}; referencia de refuerzo.\n"
                      f"hereda: sin_actuar_2030_anual\nscenario:\n  name: {base}\n{nd_yaml(nd)}", encoding="utf-8")
        y2.write_text(f"# B11: {base} con su red reforzada (pérdidas).\nhereda: {base}\nscenario:\n  name: {base}_red\n"
                      f"network:\n  folder: {red.as_posix()}\n", encoding="utf-8")
        print(f"== {base}", flush=True)
        if not (results_dir(base) / "repotenciacion" / "acciones.csv").exists() or not red.exists():
            run(["bess_research.repotenciacion", "--scenario", str(y1), "--out-network", str(red)])
        if not (results_dir(f"{base}_red") / "diagnostico" / "horas.csv").exists():
            run(["bess_research.diagnostico", "--scenario", str(y2)])
    print("FIN_LOTE")


if __name__ == "__main__":
    main()
