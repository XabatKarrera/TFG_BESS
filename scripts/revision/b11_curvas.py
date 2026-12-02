"""B11 (revisión EPSR): curvas de coste adicional frente a MW conectados (nudos 5 y 10, 2030).

Uso (raíz del repo):  python scripts/revision/b11_curvas.py
Necesita: los híbridos re-optimizados hc_hibrido_2030_n<b>_<acceso>_<p> (project_bess) y su
referencia de refuerzo hc_refuerzo_2030_n<b>_<acceso>_<p> (b11_refuerzo.py).
Salida: results/revision/B11/curvas.csv, .json y curvas.png/.pdf (figura del suplementario, en inglés).

Coste anual de red (k€/año, misma base que la Tabla 3, con Δ pérdidas frente a sin actuar SIN cliente,
de modo que las pérdidas que añade el cliente cuentan):
  híbrido  = trafo 0-1 (anualidad + O&M) + batería (anualidad + O&M) + degradación + Δ pérdidas
  refuerzo = Σ anual_eur de su repotenciación + Δ pérdidas de su red reforzada
Coste adicional = coste con cliente − coste sin cliente (híbrido 74,8; refuerzo 103,6 k€/año).
Comprobación: el híbrido sin cliente reproduce costes.csv.
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from bess_research.comparacion import valoracion as V
from bess_research.config import load_scenario, results_dir

R = Path("results")
D = Path("config/scenarios/2030/capacidad")


def commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "desconocido"


PRECIO = pd.read_parquet(R / "2030" / "baterias_2030_anual" / "profiles.parquet").price_eur_mwh.to_numpy()
REF = pd.read_csv(R / "comparacion_anual" / "2030_anual" / "sin_actuar" / "horas.csv").perdidas_mw.to_numpy()
ACTS = pd.read_csv(R / "2030" / "sin_actuar_2030_anual" / "repotenciacion" / "acciones.csv")
TRAFO = float(ACTS[ACTS.tipo.astype(str).str.startswith("trafo")].anual_eur.sum())


def dperd(x: np.ndarray) -> float:
    return float((PRECIO * (x - REF)).sum())


def coste_hibrido(nombre: str, yaml: Path) -> dict:
    d = results_dir(nombre)
    sc = load_scenario(yaml)
    c = sc["costs"]
    s = json.loads((d / "summary.json").read_text())
    design = pd.read_csv(d / "design.csv")
    design = design[design.installed == 1]  # el coste fijo por emplazamiento solo en los instalados (como costes.csv)
    op = pd.read_parquet(d / "bess_operation.parquet")
    cb = float(V.battery_capex(design, c))
    bat = V.annualized_cost(cb, 0.0, c["discount_rate"], c["lifetime_years"]) + cb * c["om_pct_capex_year"]
    degr = float(op.p_discharge_mw.sum() * c["degradation_eur_per_mwh"])
    dl = dperd(pd.read_parquet(d / "ac_comparison.parquet")[("con_bess", "losses_mw")].to_numpy())
    it = pd.read_csv(d / "iterations.csv")
    b = it[it.iteration == int(s.get("best_iteration") or len(it))].iloc[0]
    inst = [x for x in s["installed"] if x.get("installed", 1)]
    return dict(coste=TRAFO + bat + degr + dl, bateria_mw=sum(x["p_n_mw"] for x in inst),
                bateria_mwh=sum(x["e_n_mwh"] for x in inst), violaciones_ac=int(b.ac_violations),
                holgura=float(b.linear_loading_slack_pct_h), dperd=dl)


def coste_refuerzo(nombre: str) -> dict:
    acc = pd.read_csv(results_dir(nombre) / "repotenciacion" / "acciones.csv")
    x = pd.read_csv(results_dir(f"{nombre}_red") / "diagnostico" / "horas.csv").perdidas_mw.to_numpy()
    return dict(coste=float(acc.anual_eur.sum()) + dperd(x), actuaciones=", ".join(acc.nombre.astype(str)))


def main() -> None:
    costes = pd.read_csv(R / "comparacion_anual" / "costes.csv", index_col=False)
    hyb0 = coste_hibrido("baterias_hibrido_2030_anual", next(Path("config/scenarios").rglob("baterias_hibrido_2030_anual.yaml")))
    ref_csv = costes[(costes.anio == "2030_anual") & (costes.clave == "baterias_hibrido")].coste_anual_red_eur_anio.iloc[0]
    assert abs(hyb0["coste"] - ref_csv) < 5.0, f"el híbrido sin cliente no reproduce costes.csv: {hyb0['coste']:.2f} vs {ref_csv:.2f}"
    ref0 = float(costes[(costes.anio == "2030_anual") & (costes.clave == "refuerzo")].coste_anual_red_eur_anio.iloc[0])
    filas = []
    for f in sorted(D.glob("hc_hibrido_2030_n*_*_?p??.yaml")):
        m = re.match(r"hc_hibrido_2030_n(\d+)_(\w+?)_(\d)p(\d\d)$", f.stem)
        bus, acceso, p = int(m.group(1)), m.group(2), float(f"{m.group(3)}.{m.group(4)}")
        fila = dict(nudo=bus, acceso=acceso, mw=p)
        try:
            h = coste_hibrido(f.stem, f)
            fila.update(hibrido_keur=round(h["coste"] / 1e3, 2), hibrido_extra_keur=round((h["coste"] - hyb0["coste"]) / 1e3, 2),
                        bateria_mw=round(h["bateria_mw"], 3), bateria_mwh=round(h["bateria_mwh"], 3),
                        hibrido_factible=h["violaciones_ac"] == 0 and h["holgura"] == 0.0, violaciones_ac=h["violaciones_ac"])
        except FileNotFoundError:
            fila.update(hibrido_keur=np.nan)
        try:
            r = coste_refuerzo(f.stem.replace("hc_hibrido", "hc_refuerzo"))
            fila.update(refuerzo_keur=round(r["coste"] / 1e3, 2), refuerzo_extra_keur=round((r["coste"] - ref0) / 1e3, 2),
                        refuerzo_actuaciones=r["actuaciones"])
        except FileNotFoundError:
            fila.update(refuerzo_keur=np.nan)
        filas.append(fila)
    t = pd.DataFrame(filas).sort_values(["acceso", "nudo", "mw"])
    t["gana"] = np.where(t.hibrido_keur < t.refuerzo_keur, "híbrido", np.where(t.refuerzo_keur.notna(), "refuerzo", ""))
    out = R / "revision" / "B11"
    out.mkdir(parents=True, exist_ok=True)
    t.to_csv(out / "curvas.csv", index=False)
    corte = {}
    for (acc, bus), g in t.groupby(["acceso", "nudo"]):
        ok = g[g.gana == "refuerzo"]
        corte[f"{acc}_n{bus}"] = float(ok.mw.min()) if len(ok) else None
    (out / "curvas.json").write_text(json.dumps(dict(commit=commit(), fecha=datetime.now().isoformat(timespec="seconds"),
                                                     hibrido_sin_cliente_keur=round(hyb0["coste"] / 1e3, 2),
                                                     refuerzo_sin_cliente_keur=round(ref0 / 1e3, 2),
                                                     primer_mw_en_que_gana_el_refuerzo=corte), indent=2, ensure_ascii=False))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    grupos = list(t.groupby(["acceso", "nudo"]))
    fig, axs = plt.subplots(1, len(grupos), figsize=(3.4 * len(grupos), 2.8), sharey=True, squeeze=False)
    YMAX = 400.0  # los puntos no factibles (tope de batería) se marcan arriba, sin estirar el eje
    for ax, ((acc, bus), g) in zip(axs[0], grupos):
        ok = g[g.hibrido_factible == True]  # noqa: E712
        nf = g[g.hibrido_factible == False]  # noqa: E712
        ax.plot([0, *ok.mw], [hyb0["coste"] / 1e3, *ok.hibrido_keur], "o-", ms=3, label="Hybrid (re-optimised)")
        if len(nf):
            ax.plot(nf.mw, np.minimum(nf.hibrido_keur, YMAX * 0.97), "x", color="C0", ms=5,
                    label="Hybrid not feasible")
        ax.plot([0, *g.mw], [ref0 / 1e3, *g.refuerzo_keur], "s--", ms=3, label="Reinforcement")
        ax.set_ylim(0, YMAX)
        x = corte.get(f"{acc}_n{bus}")
        if x:
            ax.axvline(x, color="0.5", lw=0.8, ls=":")
        ax.set_title(f"Bus {bus}, {'flexible' if acc == 'flexible' else 'firm'} access", fontsize=8)
        ax.set_xlabel("New customer (MW)", fontsize=8)
        ax.tick_params(labelsize=7)
    axs[0][0].set_ylabel("Annual network cost (k€/yr)", fontsize=8)
    axs[0][0].legend(fontsize=7, frameon=False)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(out / f"curvas.{ext}", dpi=300)
    pd.set_option("display.width", 250)
    print(t.to_string(index=False))
    print(json.dumps(corte, indent=2))


if __name__ == "__main__":
    main()
