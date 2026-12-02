"""R1-5 (revisión EPSR): error por mantener fija la componente reactiva al contratar reducción de demanda.

Uso (raíz del repo; segundos):  python scripts/revision/r1_5_reactiva.py
Salida: results/revision/R1-5/reactiva.csv (+ .json).

El modelo trata la reducción de demanda como una inyección activa (L^Q fijo en el punto de
linealización) y la validación AC hace lo mismo. Si la reducción se hace a factor de potencia
constante, la reactiva de la carga también baja: ΔQ_b = tanφ_b · P_flex,b. Estimación de primer orden
para cada elemento ℓ y hora h, con P y Q del diagnóstico AC del plan (comparacion_anual/2050_anual/flex_hibrido):
    L'_ℓ,h = sqrt(P² + (Q − Σ_{b aguas abajo de ℓ} ΔQ_b)²) / S_n · 100
Se dan la diferencia máxima L − L' (puntos de carga) y la carga máxima con y sin el ajuste. Si L' ≤ L,
fijar Q es conservador (el plan real carga menos la red de lo que supone el modelo).
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pandapower.topology as top

from bess_research.config import load_scenario
from bess_research.network import build_network

R = Path("results")
CFG = Path("config/scenarios")
D = R / "comparacion_anual" / "2050_anual" / "flex_hibrido"


def main() -> None:
    sc = load_scenario(sorted(CFG.rglob("flex_hibrido_2050_anual_p25.yaml"))[0])
    net = build_network(sc)
    op = pd.read_parquet(R / "2050" / "flex_hibrido_2050_anual_p25" / "bess_operation.parquet")
    pf = op.pivot_table(index="time", columns="bus", values="p_flex_mw", aggfunc="sum").fillna(0.0)
    pf = pf.loc[:, (pf.abs() > 1e-9).any()]
    ld = net.load
    tan = {int(b): float(g.q_mvar.sum() / g.p_mw.sum()) for b, g in ld.groupby("bus") if g.p_mw.sum() > 0}
    dq = pd.DataFrame({b: pf[b].to_numpy() * tan.get(int(b), 0.0) for b in pf.columns})   # MVAr por nudo y hora
    raiz = set(net.ext_grid.bus.astype(int))
    filas = []
    for tipo, tabla, extremo, pcol, qcol, fich, idcol in (
            ("línea", net.line, "to_bus", "p_from_mw", "q_from_mvar", "lineas.csv", "linea"),
            ("trafo", net.trafo, "lv_bus", "p_hv_mw", "q_hv_mvar", "trafos.csv", "trafo")):
        x = pd.read_csv(D / fich)
        for i, row in tabla.iterrows():
            kw = {"include_lines": net.line.index.drop(i)} if tipo == "línea" else {"include_trafos": net.trafo.index.drop(i)}
            g = top.create_nxgraph(net, respect_switches=True, **kw)
            lado = int(row[extremo])
            comp = next(c for c in top.connected_components(g) if lado in c)
            if comp & raiz:
                continue
            abajo = [b for b in dq.columns if int(b) in comp]
            if not abajo:
                continue
            e = x[x[idcol] == i].sort_values("hora")
            P, Q, L = e[pcol].to_numpy(), e[qcol].to_numpy(), e.carga_pct.to_numpy()
            S = np.hypot(P, Q)
            sn = np.nanmedian(np.where(L > 1, S / L * 100, np.nan))
            dQ = dq[abajo].sum(axis=1).to_numpy()
            L2 = np.hypot(P, Q - dQ) / sn * 100
            m = dQ > 1e-6
            filas.append(dict(tipo=tipo, elemento=row["name"], nudos_flex_aguas_abajo=",".join(map(str, abajo)),
                              horas_con_flex=int(m.sum()), carga_max=round(float(L.max()), 2),
                              carga_max_ajustada=round(float(L2.max()), 2),
                              dif_max_pp=round(float((L - L2)[m].max()) if m.any() else 0.0, 2),
                              dif_media_pp=round(float((L - L2)[m].mean()) if m.any() else 0.0, 3),
                              conservador=bool((L2 <= L + 1e-6).all()),
                              horas_sobre_80=int((L > 80.0).sum()), horas_sobre_80_ajustada=int((L2 > 80.0).sum()),
                              exceso_max_ajustado_pp=round(float(max(L2.max() - 80.0, 0.0)), 2),
                              horas_Q_linea_negativa=int((Q < 0).sum())))
    t = pd.DataFrame(filas)
    out = R / "revision" / "R1-5"
    out.mkdir(parents=True, exist_ok=True)
    t.to_csv(out / "reactiva.csv", index=False)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    (out / "reactiva.json").write_text(json.dumps(dict(commit=commit, fecha=datetime.now().isoformat(timespec="seconds"),
                                                       tan_phi=tan, flex_max_mw=float(pf.sum(axis=1).max())), indent=2))
    pd.set_option("display.width", 200)
    print(t.to_string(index=False))
    print("tanφ por nudo:", {k: round(v, 3) for k, v in tan.items()}, "| flex máx. total MW:", round(float(pf.sum(axis=1).max()), 3))


if __name__ == "__main__":
    main()
