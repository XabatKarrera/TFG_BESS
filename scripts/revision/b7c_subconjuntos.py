"""B7(c) (revisión EPSR): los 2^n subconjuntos de refuerzo frente al híbrido secuencial. Filtro.

Uso (raíz del repo):  python scripts/revision/b7c_subconjuntos.py
Salida: results/revision/B7/subconjuntos_<año>.csv (+ .json con commit, fecha y supuestos).

Elementos: los de repotenciacion/acciones.csv de sin_actuar (2030: L1-2, L2-3, T0-1; 2050: además
L3-8 y T0-12). Para cada subconjunto S reforzado, los elementos que quedan fuera de S deben
aliviarse con flexibilidad (2050, flex_hibrido_2050_anual_p25) o batería (2030, híbrido).

Supuesto (red radial): el exceso horario de un elemento sobre el 80 % depende de la carga aguas
abajo y casi no cambia al reforzar otros elementos (solo por pérdidas); se toma del diagnóstico
sin actuar (carga activa con signo, como en B1).

Filtro, para cada S:
  1. Factibilidad (2050): para cada e fuera de S y cada hora, exceso_e(t) <= flexibilidad disponible
     aguas abajo de e (Σ min(max_mw, f·demanda) de los nudos con flexibilidad) + TOL. Si falla en
     alguna hora, S es infactible (condición necesaria).
  2. Cota inferior de coste (k€/año): refuerzo(S) + cota del alivio + cota de Δ pérdidas, con
       2050: alivio >= precio_flex · max_e Σ_t exceso_e(t)
       2030: alivio >= coste anual de la batería mínima max_e [P_min,e, E_min,e] (sequent-peak, B1)
       Δ pérdidas >= −(coste de todas las pérdidas sin actuar) (las pérdidas no bajan de cero).
     Si la cota supera el mejor coste conocido del año, S queda dominado.
Comprobación: el plan conocido (2030 {T0-1}, 2050 {T0-1, T0-12}) debe pasar el filtro y su cota
no debe superar su coste real.
"""
from __future__ import annotations

import itertools
import json
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pandapower.topology as top

from bess_research.config import load_scenario
from bess_research.energia_acumulada import carga_activa_con_signo, exceso_y_margen, sequent_peak
from bess_research.network import build_network, build_profiles, bus_demand_mw

R = Path("results")
CFG = Path("config/scenarios")
TOL_MW = 0.1
L_MAX = 80.0
# Mejor coste conocido (k€/año, con Δ pérdidas; costes.csv) y plan que lo da
def _mejor() -> dict:
    """Coste del mejor plan conocido de cada año (k€/año), leído de la comparación (mismos € que el resto).

    Antes estaba escrito a mano (74,82 / 172,64, € de 2015) y quedó desfasado con el IPC (16-11).
    """
    import pandas as _pd
    c = _pd.read_csv(Path("results/comparacion_anual/costes.csv"))
    def v(anio, clave):
        f = c[(c.anio == f"{anio}_anual") & (c.clave == clave)]
        assert len(f) == 1, f"costes.csv: falta {clave} {anio}"
        return round(float(f.coste_anual_red_eur_anio.iloc[0]) / 1e3, 2)
    return {"2030": (v(2030, "baterias_hibrido"), {"Trafo 0-1"}),
            "2050": (v(2050, "flex_hibrido"), {"Trafo 0-1", "Trafo 0-12"})}


MEJOR = _mejor()
ESC = {"2030": "baterias_hibrido_2030_anual", "2050": "flex_hibrido_2050_anual_p25"}


def commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "desconocido"


def crf(r: float, n: int) -> float:
    return r / (1 - (1 + r) ** -n)


def yaml_de(nombre: str) -> Path:
    hits = sorted(CFG.rglob(f"{nombre}.yaml"))
    if not hits:
        raise SystemExit(f"no encuentro {nombre}.yaml")
    return hits[0]


def exceso(anio: str, acts: pd.DataFrame) -> dict[str, np.ndarray]:
    d = R / anio / f"sin_actuar_{anio}_anual" / "diagnostico"
    li, tr = pd.read_csv(d / "lineas.csv"), pd.read_csv(d / "trafos.csv")
    out = {}
    for a in acts.itertuples():
        if str(a.tipo).startswith("trafo"):
            x = tr[tr.trafo == a.elemento].sort_values("hora")
            lp, cap, sn = carga_activa_con_signo(x.carga_pct.to_numpy(), x.p_hv_mw.to_numpy(), x.q_hv_mvar.to_numpy(), L_MAX)
        else:
            x = li[li.linea == a.elemento].sort_values("hora")
            lp, cap, sn = carga_activa_con_signo(x.carga_pct.to_numpy(), x.p_from_mw.to_numpy(), x.q_from_mvar.to_numpy(), L_MAX)
        out[a.nombre] = exceso_y_margen(lp, cap, sn)
    return out


def aguas_abajo(net, tipo: str, idx: int) -> set[int]:
    lines, trafos = net.line.index, net.trafo.index
    if tipo.startswith("trafo"):
        g = top.create_nxgraph(net, respect_switches=True, include_trafos=trafos.drop(idx))
        lado = int(net.trafo.at[idx, "lv_bus"])
    else:
        g = top.create_nxgraph(net, respect_switches=True, include_lines=lines.drop(idx))
        lado = int(net.line.at[idx, "to_bus"])
    raiz = set(net.ext_grid.bus.astype(int))
    comp = next(c for c in top.connected_components(g) if lado in c)
    if comp & raiz:  # el otro extremo es el lejano
        lado = int(net.trafo.at[idx, "hv_bus"]) if tipo.startswith("trafo") else int(net.line.at[idx, "from_bus"])
        comp = next(c for c in top.connected_components(g) if lado in c)
    return {int(b) for b in comp}


def coste_perdidas_sin_actuar(anio: str) -> float:
    f = R / anio / f"baterias_{anio}_anual" / "profiles.parquet"
    if not f.exists():
        f = R / "2030" / "baterias_2030_anual" / "profiles.parquet"
    p = pd.read_parquet(f).price_eur_mwh.to_numpy()
    x = pd.read_csv(R / "comparacion_anual" / f"{anio}_anual" / "sin_actuar" / "horas.csv").perdidas_mw.to_numpy()
    return float((p * x).sum())


def analizar(anio: str) -> tuple[pd.DataFrame, dict]:
    acts = pd.read_csv(R / anio / f"sin_actuar_{anio}_anual" / "repotenciacion" / "acciones.csv")
    sc = load_scenario(yaml_de(ESC[anio]))
    sc0 = load_scenario(yaml_de(f"sin_actuar_{anio}_anual"))
    net0, prof = build_network(sc0), build_profiles(sc0)
    exc = exceso(anio, acts)
    anual = dict(zip(acts.nombre, acts.anual_eur))
    perd = coste_perdidas_sin_actuar(anio)
    abajo = {a.nombre: aguas_abajo(net0, str(a.tipo), int(a.elemento)) for a in acts.itertuples()}

    alivio, disp = {}, {}
    if anio == "2050":
        fx = sc["flexibility"]
        cands = [int(b) for b in sc["battery"]["candidate_buses"]]
        fbus = {int(b) for b in (fx.get("buses") or cands)}
        dem = bus_demand_mw(net0, prof, cands, fx.get("load_categories") or None)
        cap = np.minimum(float(fx["max_mw"]), float(fx.get("max_share_of_load", 1.0)) * dem)
        for n in acts.nombre:
            cols = [i for i, b in enumerate(cands) if b in fbus and b in abajo[n]]
            disp[n] = cap[:, cols].sum(axis=1) if cols else np.zeros(len(prof))
            alivio[n] = float(fx["price_eur_mwh"]) * float(exc[n][0].sum())
    else:
        c, bat = sc["costs"], sc["battery"]
        eta = float(bat["efficiency_charge"]) * float(bat["efficiency_discharge"])
        f_an = crf(float(c["discount_rate"]), int(c["lifetime_years"])) + float(c.get("om_pct_capex_year", 0.0))
        for n in acts.nombre:
            d, h = exc[n]
            e_min, ok = sequent_peak(d, h, eta=eta)
            p_min = float(d.max())
            alivio[n] = (f_an * (c["capex_energy_eur_per_mwh"] * e_min + c["capex_power_eur_per_mw"] * p_min
                                 + (c["capex_fixed_eur_per_site"] if p_min > 0 else 0.0))) if ok else np.inf

    filas = []
    for k in range(len(acts) + 1):
        for S in itertools.combinations(list(acts.nombre), k):
            S = set(S)
            fuera = [n for n in acts.nombre if n not in S]
            horas_inf = {n: int((exc[n][0] > disp[n] + TOL_MW).sum()) for n in fuera} if anio == "2050" else {}
            factible = all(v == 0 for v in horas_inf.values())
            lb_alivio = max([alivio[n] for n in fuera], default=0.0)
            lb = (sum(anual[n] for n in S) + lb_alivio - perd) / 1e3
            mejor = MEJOR[anio][0]
            estado = ("infactible" if not factible else "dominado" if lb > mejor + 1e-6 else "candidato")
            filas.append(dict(anio=anio, reforzados=" + ".join(sorted(S)) or "(ninguno)", n=len(S),
                              refuerzo_keur=round(sum(anual[n] for n in S) / 1e3, 2),
                              cota_alivio_keur=round(lb_alivio / 1e3, 2) if np.isfinite(lb_alivio) else np.inf,
                              cota_total_keur=round(lb, 2) if np.isfinite(lb) else np.inf,
                              horas_sin_flex_suficiente=json.dumps(horas_inf, ensure_ascii=False) if horas_inf else "",
                              estado=estado, es_plan_conocido=S == MEJOR[anio][1]))
    t = pd.DataFrame(filas)
    conocido = t[t.es_plan_conocido].iloc[0]
    assert conocido.estado == "candidato", f"{anio}: el plan conocido no pasa el filtro ({conocido.estado})"
    assert conocido.cota_total_keur <= MEJOR[anio][0] + 1e-6, f"{anio}: la cota del plan conocido supera su coste"
    info = dict(cota_perdidas_keur=round(-perd / 1e3, 2), aguas_abajo={n: sorted(v) for n, v in abajo.items()},
                exceso_mwh={n: round(float(exc[n][0].sum()), 1) for n in acts.nombre},
                exceso_max_mw={n: round(float(exc[n][0].max()), 3) for n in acts.nombre})
    return t, info


def main() -> None:
    out = R / "revision" / "B7"
    out.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 250)
    for anio in ("2030", "2050"):
        t, info = analizar(anio)
        t.to_csv(out / f"subconjuntos_{anio}.csv", index=False)
        (out / f"subconjuntos_{anio}.json").write_text(json.dumps(
            dict(commit=commit(), fecha=datetime.now().isoformat(timespec="seconds"), tol_mw=TOL_MW,
                 mejor_conocido_keur=MEJOR[anio][0], **info), indent=2, ensure_ascii=False))
        print(f"\n== {anio}  (cota de Δ pérdidas {info['cota_perdidas_keur']} k€/año; exceso MWh {info['exceso_mwh']})")
        print(t.drop(columns=["anio"]).to_string(index=False))
        print("candidatos para MILP:", t.loc[t.estado == "candidato", "reforzados"].tolist())


if __name__ == "__main__":
    main()
