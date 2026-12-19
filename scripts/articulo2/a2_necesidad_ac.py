"""Artículo 2 · revisión EPSR (2.ª ronda, R1-M2): necesidad AC hora a hora en cada año de la trayectoria.

Para cada año t (por defecto 2029–2037) y cada hora candidata (carga lineal de la 2-3 ≥ LIM − 2 puntos):
  · red del año t: cargas P y Q interpoladas hora a hora entre los escenarios anuales
    (2025 base → 2030 sin actuar para t ≤ 2030; 2030 → 2050 sin actuar después), así que la COMPOSICIÓN
    de la demanda (VE, residencial, C&I) cambia con el año, en lugar de escalar todo por un mismo α;
  · T0-1 a 31,5 MVA (hipótesis común con el Art. 1; 50 MVA desde 2036 con --trafo-2036);
  · flujo AC → carga de la 2-3; si pasa del límite, bisección del recorte repartido por demanda en los
    nudos aguas abajo (P y Q a factor de potencia constante) hasta dejarla en el límite → V_ac(t, h).
  · Rebote (--rebote): la energía recortada cada día vuelve a las 22 y 23 h en cargas residenciales y de VE
    (50 % y 100 %); carga máxima de la 2-3 en esas horas.
Salidas (se van añadiendo año a año; --reanudar salta los años ya escritos):
    results/articulo2/necesidad_ac_trayectoria.csv   anio, hora, L_lin, L_ac, V_lin, V_ac, vmin_pu, L12_tras
    results/articulo2/rebote_trayectoria.csv         anio, dia, payback, L_sin, L_rebote
PESADO (decenas de miles de flujos AC): lanzarlo de noche. Prueba corta primero:
    nice -n 19 python scripts/articulo2/a2_necesidad_ac.py --anios 2030 --max-horas 3
Noche:
    nice -n 19 python scripts/articulo2/a2_necesidad_ac.py --reanudar --rebote
"""
from __future__ import annotations

import argparse
import copy
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bess_research.network as N                                   # noqa: E402
from bess_research.config import load_scenario                        # noqa: E402
from a2_proveedores_2030 import asegurar_ve_y_crecimiento, nudos_aguas_abajo   # noqa: E402
import a2_curva_oferta_bateria as CB                                  # noqa: E402
import a2_trayectoria as T                                            # noqa: E402

OUT = Path("results/articulo2")
SAL = OUT / "necesidad_ac_trayectoria.csv"
SAL_R = OUT / "rebote_trayectoria.csv"
ESC = {2025: Path("config/scenarios/2025/base_2025.yaml"),
       2030: Path("config/scenarios/2030/sin_actuar_2030_anual.yaml"),
       2050: Path("config/scenarios/2050/sin_actuar_2050_anual.yaml")}
S_LIN = 19.55
MARGEN_CAND = 2.0          # puntos por debajo del límite para considerar una hora candidata


def preparar(ruta: Path, sn_t01: float):
    cfg = load_scenario(ruta)
    net = N.build_network(cfg)
    prof = N.build_profiles(cfg)
    asegurar_ve_y_crecimiento(net, cfg, prof)
    t01 = net.trafo.index[(net.trafo.hv_bus == 0) & (net.trafo.lv_bus == 1)]
    net.trafo.loc[t01, "sn_mva"] = sn_t01
    return net, prof


def linea(n, a, b):
    return n.line.index[((n.line.from_bus == a) & (n.line.to_bus == b)) |
                        ((n.line.from_bus == b) & (n.line.to_bus == a))][0]


def _clave(load):
    """Clave para emparejar cargas entre escenarios: el nombre si es único; si no, (nudo, categoría, orden)."""
    nm = load["name"] if "name" in load else None
    if nm is not None and nm.notna().all() and nm.is_unique:
        return nm.astype(str).values
    cat = load["categoria"].astype(str) if "categoria" in load else pd.Series("", index=load.index)
    k = load.bus.astype(str) + "|" + cat
    return (k + "|" + k.groupby(k).cumcount().astype(str)).values


AVISO = {}


def red_hora(redes, t: int, h: int):
    """Red del año t en la hora h: P y Q de cada carga interpoladas entre los dos escenarios que lo rodean.
    Se parte del escenario posterior (incluye las cargas nuevas, p. ej. el VE); una carga que no existe en el
    anterior cuenta como 0 en él, así que entra poco a poco."""
    a, b = (2025, 2030) if t <= 2030 else (2030, 2050)
    w = (t - a) / (b - a)
    na = N.network_at(*redes[a], h)
    nb = N.network_at(*redes[b], h)
    n = copy.deepcopy(nb)
    ka, kb = _clave(na.load), _clave(nb.load)
    if (a, b) == (2030, 2050):          # la recarga en valle de 2030 pasa a ser gestionada en 2050 (mismos nudos)
        ka = np.array([str(k).replace("ve_hogar_valle_", "ve_hogar_gestionada_") for k in ka])
    for c in ("p_mw", "q_mvar"):
        va = pd.Series(na.load[c].values, index=ka)
        n.load[c] = (1 - w) * va.reindex(kb).fillna(0.0).values + w * nb.load[c].values
    if (a, b) not in AVISO:
        solo_a, solo_b = set(ka) - set(kb), set(kb) - set(ka)
        AVISO[(a, b)] = True
        print(f"   interpolación {a}→{b}: {len(kb)} cargas; {len(solo_b)} nuevas en {b} (entran desde 0); "
              f"{len(solo_a)} solo en {a} (se ignoran: {sorted(solo_a)[:5]})")
    return n


def correr(n0, recorte: dict | None, l23: int, l12: int):
    n = copy.deepcopy(n0)
    for bus, x in (recorte or {}).items():
        sel = n.load.bus == bus
        p = n.load.loc[sel, "p_mw"].sum()
        if p > 0:
            f = max(0.0, 1 - x / p)
            n.load.loc[sel, ["p_mw", "q_mvar"]] *= f
    N.run_ac(n)
    return (float(n.res_line.at[l23, "loading_percent"]), float(n.res_line.at[l12, "loading_percent"]),
            float(n.res_bus.vm_pu.min()))


def reparto(n0, buses, total):
    p = n0.load[n0.load.bus.isin(buses)].groupby("bus").p_mw.sum()
    return {int(b): total * v / p.sum() for b, v in p.items()}


def v_ac(n0, abajo, l23, l12, lim, xmax=3.0, it=14):
    L0, L12_0, vmin0 = correr(n0, None, l23, l12)
    if L0 <= lim:
        return L0, 0.0, vmin0, L12_0
    lo, hi = 0.0, xmax
    for _ in range(it):
        mid = (lo + hi) / 2
        L, _, _ = correr(n0, reparto(n0, abajo, mid), l23, l12)
        lo, hi = (mid, hi) if L > lim else (lo, mid)
    _, L12, vmin = correr(n0, reparto(n0, abajo, hi), l23, l12)
    return L0, hi, vmin, L12


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--anios", default="2029-2037", help="p. ej. 2029-2037 o 2030,2034")
    ap.add_argument("--limite", type=float, default=80.0)
    ap.add_argument("--max-horas", type=int, default=None, help="prueba corta: solo las N horas de más carga")
    ap.add_argument("--reanudar", action="store_true")
    ap.add_argument("--rebote", action="store_true")
    ap.add_argument("--trafo-2036", action="store_true", help="T0-1 a 50 MVA desde 2036 (trayectoria del Art. 1)")
    ap.add_argument("--esc-2025", default=None, help="ruta del escenario base 2025 (si no es la de ESC)")
    ap.add_argument("--esc-2030", default=None)
    ap.add_argument("--esc-2050", default=None)
    a = ap.parse_args()
    for k in (2025, 2030, 2050):
        if getattr(a, f"esc_{k}"):
            ESC[k] = Path(getattr(a, f"esc_{k}"))
    anios = (list(range(int(a.anios.split("-")[0]), int(a.anios.split("-")[1]) + 1)) if "-" in a.anios
             else [int(x) for x in a.anios.split(",")])
    for p in ESC.values():
        if not p.exists():
            sys.exit(f"No existe {p}: pásale la ruta con --esc-2025/--esc-2030/--esc-2050 o corrige ESC.")
    hechos = set(pd.read_csv(SAL).anio) if (a.reanudar and SAL.exists()) else set()

    # serie lineal de la trayectoria (la misma de a2_trayectoria.py) para elegir las horas candidatas
    dz = pd.read_csv(CB.A.DESIGN)
    bus = int(dz.loc[dz.installed == 1, "bus"].iloc[0])
    series = T.buscar_series()
    acx = pd.read_parquet(CB.AC)[("sin_bess", "max_line_loading_pct")].to_numpy(float)
    K = float(acx.max() / T.interp(series, 2030).to_numpy().max())

    for t in anios:
        if t in hechos:
            print(f"{t}: ya hecho, lo salto"); continue
        t0 = time.time()
        sn = 50.0 if (a.trafo_2036 and t >= 2036) else 31.5
        redes = {k: preparar(p, sn) for k, p in ESC.items()}
        n_ref = N.network_at(*redes[2030], 0)
        l23, l12 = linea(n_ref, 2, 3), linea(n_ref, 1, 2)
        abajo = [b for b in nudos_aguas_abajo(redes[2030][0]) if b != 2]
        Llin = K * T.interp(series, t)["Line 2-3"].to_numpy()
        cand = np.flatnonzero(Llin >= a.limite - MARGEN_CAND)
        if a.max_horas:
            cand = cand[np.argsort(-Llin[cand])][:a.max_horas]
        filas = []
        for h in cand:
            n0 = red_hora(redes, t, int(h))
            L0, V, vmin, L12 = v_ac(n0, abajo, l23, l12, a.limite)
            filas.append({"anio": t, "hora": int(h), "L_lin": Llin[h], "L_ac": L0,
                          "V_lin": max(0.0, (Llin[h] - a.limite) / S_LIN), "V_ac": V, "vmin_pu": vmin, "L12_tras": L12})
        df = pd.DataFrame(filas)
        df.round(5).to_csv(SAL, mode="a", header=not SAL.exists(), index=False)
        nec = df[df.V_ac > 0]
        print(f"{t}: {len(cand)} horas candidatas, {len(nec)} con necesidad AC · V_ac máx {nec.V_ac.max() if len(nec) else 0:.3f} MW "
              f"(lineal {df.V_lin.max():.3f}) · {time.time() - t0:.0f} s")

        if a.rebote and len(nec):
            n_cat = N.network_at(*redes[2030], 0).load
            cat = n_cat.categoria.astype(str).str.lower()
            buses_rv = sorted(set(n_cat.bus[cat.str.contains("resid|ve")]) & set(abajo))
            fr = []
            for dia, g in nec.groupby(nec.hora // 24):
                e = g.V_ac.sum()                                   # MWh recortados ese día
                for pb in (0.5, 1.0):
                    Lmax_sin, Lmax_reb = 0.0, 0.0
                    for hh in (22, 23):
                        n0 = red_hora(redes, t, int(dia * 24 + hh))
                        Ls, _, _ = correr(n0, None, l23, l12)
                        Lr, _, _ = correr(n0, reparto(n0, buses_rv, -pb * e / 2), l23, l12)
                        Lmax_sin, Lmax_reb = max(Lmax_sin, Ls), max(Lmax_reb, Lr)
                    fr.append({"anio": t, "dia": int(dia), "payback": pb, "energia_mwh": e,
                               "L_sin": Lmax_sin, "L_rebote": Lmax_reb})
            fr = pd.DataFrame(fr)
            fr.round(4).to_csv(SAL_R, mode="a", header=not SAL_R.exists(), index=False)
            print(f"      rebote: carga máx. 22–24 h = {fr.groupby('payback').L_rebote.max().round(1).to_dict()} "
                  f"(sin rebote {fr.L_sin.max():.1f} %)")
    print(f"Escrito {SAL}" + (f" y {SAL_R}" if a.rebote else ""))


if __name__ == "__main__":
    main()
