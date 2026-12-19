"""B3 (revisión EPSR): segunda red — CIGRE MV con la carga de las barras de la subestación repartida.

Uso (raíz del repo; ~6–10 min, solo diagnósticos AC del año base):
    python scripts/revision/b3_red.py

En CIGRE MV, los nudos 1 y 12 (barras de MT de la subestación) concentran ~40 MW de los ~45 MW.
Se reparte una fracción α_f de las cargas de esos nudos (residencial y C/I por separado) entre las
cargas de la misma categoría del alimentador f, en proporción a su potencia; el resto se queda en
la barra como «otros alimentadores» de la subestación. La carga total no cambia.
α_f se calibra por bisección para que la línea de cabecera de cada alimentador (1-2 y 12-13)
llegue al OBJETIVO % en la punta del año base (base_2025, diagnóstico AC de 8760 h).
Salida: networks/cigre_mv_repartida/ y results/revision/B3/calibracion.json.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pandas as pd
import pandapower.topology as top

from bess_research.config import load_scenario
from bess_research.diagnostico import diagnose
from bess_research.network import build_network

CFG = Path("config/scenarios")
OBJETIVO = 70.0          # % de carga de la cabecera en la punta de 2025
TOL = 0.5                # puntos
ALIM = {1: "Line 1-2", 12: "Line 12-13"}   # barra de subestación → línea de cabecera
OUT = Path("networks/cigre_mv_repartida")


def leer(f: Path) -> pd.DataFrame:
    df = pd.read_csv(f)
    return df.set_index(df.columns[0]) if df.columns[0] == "index" or df.columns[0].startswith("Unnamed") else df


def buses_alimentador(net, barra: int) -> set[int]:
    g = top.create_nxgraph(net, respect_switches=True, include_trafos=False)
    otras = set(ALIM) - {barra}
    for o in otras:
        g.remove_node(o) if o in g else None
    comp = next(c for c in top.connected_components(g) if barra in c)
    return {int(b) for b in comp} - {barra}


def construir(src: Path, alpha: dict[int, float], abajo: dict[int, set[int]]) -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(src, OUT)
    ld = leer(src / "load.csv")
    nuevo = ld.copy()
    for barra, a in alpha.items():
        for cat in ld.categoria.unique():
            fuente = ld[(ld.bus == barra) & (ld.categoria == cat)]
            dest = ld[ld.bus.isin(abajo[barra]) & (ld.categoria == cat)]
            if fuente.empty or dest.empty or a <= 0:
                continue
            for i, s in fuente.iterrows():
                mov = a * s.p_mw
                for col in ("p_mw", "q_mvar", "sn_mva"):
                    nuevo.at[i, col] = s[col] * (1 - a)
                w = dest.p_mw / dest.p_mw.sum()
                for j in dest.index:
                    for col in ("p_mw", "q_mvar", "sn_mva"):
                        nuevo.at[j, col] += s[col] * a * w[j]
            assert abs(nuevo.p_mw.sum() - ld.p_mw.sum()) < 1e-9
    nuevo.to_csv(OUT / "load.csv", index=nuevo.index.name is not None)
    y = OUT / "network.yaml"
    if y.exists():
        y.write_text(y.read_text().replace("name: cigre_mv", "name: cigre_mv_repartida"))


def cabeceras(sc: dict) -> dict[int, float]:
    t = diagnose(sc, None)
    li = t["lineas"]
    return {b: float(li[li.nombre == n].carga_pct.max()) for b, n in ALIM.items()}


def main() -> None:
    sc = load_scenario(CFG / "2025" / "base_2025.yaml")
    src = Path(sc["network"]["folder"])
    abajo = {b: buses_alimentador(build_network(sc), b) for b in ALIM}
    print("alimentadores:", {b: sorted(v) for b, v in abajo.items()}, flush=True)
    lo, hi = {b: 0.0 for b in ALIM}, {b: 1.0 for b in ALIM}
    sc_r = json.loads(json.dumps(sc))
    sc_r["network"]["folder"] = OUT.as_posix()
    construir(src, lo, abajo)
    c0 = cabeceras(sc_r)
    print("α = 0:", c0, flush=True)
    hist = [dict(alpha=dict(lo), cabecera=c0)]
    alpha = {b: 0.5 for b in ALIM}
    for it in range(12):
        construir(src, alpha, abajo)
        c = cabeceras(sc_r)
        hist.append(dict(alpha=dict(alpha), cabecera=c))
        print(f"it {it}: α={ {b: round(a, 4) for b, a in alpha.items()} } → cabecera={ {b: round(v, 1) for b, v in c.items()} }", flush=True)
        if all(abs(c[b] - OBJETIVO) <= TOL for b in ALIM):
            break
        for b in ALIM:
            if abs(c[b] - OBJETIVO) <= TOL:
                continue
            (hi if c[b] > OBJETIVO else lo)[b] = alpha[b]
            alpha[b] = 0.5 * (lo[b] + hi[b])
    else:
        print("AVISO: no converge en 12 iteraciones")
    out = Path("results/revision/B3")
    out.mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    (out / "calibracion.json").write_text(json.dumps(dict(commit=commit, fecha=datetime.now().isoformat(timespec="seconds"),
                                                          objetivo_pct=OBJETIVO, alpha=alpha, cabecera_final=c,
                                                          alimentadores={b: sorted(v) for b, v in abajo.items()},
                                                          historial=hist), indent=2))
    print("red:", OUT, "| α final:", alpha)


if __name__ == "__main__":
    main()
