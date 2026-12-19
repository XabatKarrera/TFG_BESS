"""B1 (R1-1, R3-2): prueba de energía acumulada (sequent-peak) para el almacenamiento aguas abajo.

Para cada línea y trafo, a partir del diagnóstico AC sin actuar (8760 h):

1. Carga activa con signo (como en la Ec. 3):  L^P = L · P / |S|,  L^Q = L · Q / |S|,
   límite  cap = sqrt(L_max² − (L^Q)²).  Así el flujo inverso no se confunde con margen.
2. Exceso  d_t = max(L^P − cap, 0)  y margen de recarga  h_t = max(cap − L^P, 0),  en MW
   (×S_n/100, con S_n = |S| / L estimada por elemento).
3. Sequent-peak (Rippl) cíclico con rendimiento η_rt en la recarga:
       K_t = max(0, K_{t−1} + d_t − η_rt · h_t),   E_min = max_t K_t   (dos pasadas: año cíclico).
   E_min es la energía útil MÍNIMA que necesita cualquier recurso que solo desplaza energía aguas
   abajo del elemento, con potencia ilimitada y recarga a tope del margen (cota inferior).
   Si la recarga del año no cubre los excesos (Σ d > η_rt Σ h), no hay tamaño que valga.
4. Prueba diaria (almacenamiento de ciclo diario): ventanas de 24 h que empiezan a la hora h0
   (h0 = 0: día natural, como la Ec. 5; h0 = 12: empareja la punta de la tarde con el valle de la
   noche siguiente). El año se trata como cíclico, sin ventanas incompletas.
   Una ventana es imposible para ciclo diario si  Σ d > η_rt Σ h  dentro de ella; E_min diaria es
   el máximo del sequent-peak de cada ventana empezando vacía.

Uso:  python -m bess_research.energia_acumulada --anio 2050
Salida: results/revision/B1/energia_acumulada_<anio>.csv y metadatos .json
"""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ETA_RT = 0.9
L_MAX = 80.0


# ------------------------------------------------------------------ núcleo (probado en tests)
def carga_activa_con_signo(carga_pct, p_mw, q_mvar, l_max: float = L_MAX):
    """(L^P, cap, S_n) por hora. S_n se estima como mediana de |S|/L sobre las horas con carga."""
    carga, p, q = (np.asarray(x, float) for x in (carga_pct, p_mw, q_mvar))
    s = np.hypot(p, q)
    with np.errstate(divide="ignore", invalid="ignore"):
        lp = np.where(s > 1e-9, carga * p / s, 0.0)
        lq = np.where(s > 1e-9, carga * q / s, 0.0)
        sn_h = np.where(carga > 1.0, s / carga * 100.0, np.nan)
    sn = float(np.nanmedian(sn_h)) if np.isfinite(sn_h).any() else np.nan
    cap = np.sqrt(np.maximum(l_max ** 2 - lq ** 2, 0.0))
    return lp, cap, sn


def exceso_y_margen(lp, cap, sn):
    """Exceso sobre el límite y margen de recarga (MW), en el sentido directo del flujo."""
    d = np.maximum(lp - cap, 0.0) * sn / 100.0
    h = np.maximum(cap - lp, 0.0) * sn / 100.0
    return d, h


def sequent_peak(d, h, eta: float = ETA_RT, dt: float = 1.0) -> tuple[float, bool]:
    """(E_min en MWh, factible) con operación cíclica: el recurso acaba el horizonte como empezó.

    Factible = la recarga útil del horizonte cubre los excesos (si no, ningún tamaño basta).
    Rippl sobre dos pasadas: la segunda recoge los excesos del principio que se recargan al final.
    """
    neto = (np.asarray(d, float) - eta * np.asarray(h, float)) * dt
    if neto.sum() > 1e-9:
        return float("inf"), False
    k, kmax = 0.0, 0.0
    for _ in range(2):
        for x in neto:
            k = max(0.0, k + x)
            kmax = max(kmax, k)
    return kmax, True


def prueba_diaria(d, h, eta: float = ETA_RT, h0: int = 12, dt: float = 1.0) -> tuple[int, float]:
    """(nº de ventanas de 24 h imposibles para ciclo diario, E_min de ciclo diario en MWh).

    Las ventanas empiezan a la hora h0 y el año se trata como cíclico: la última ventana se cierra
    con las primeras horas del año, así que no hay ventanas incompletas.
    """
    d = np.roll(np.asarray(d, float), -h0)
    h = np.roll(np.asarray(h, float), -h0)
    n = len(d) // 24 * 24
    if n != len(d):
        raise ValueError("prueba_diaria: el horizonte debe tener un número entero de días")
    imposibles, emax = 0, 0.0
    for dd, hh in zip(d.reshape(-1, 24), h.reshape(-1, 24)):
        if dd.sum() <= 0:
            continue
        e, ok = sequent_peak(dd, hh, eta, dt)
        if ok:
            emax = max(emax, e)
        else:
            imposibles += 1
    return imposibles, emax


# ------------------------------------------------------------------ aplicación al diagnóstico
def analizar(diag: Path, l_max: float = L_MAX, eta: float = ETA_RT, h0s=(0, 12)) -> pd.DataFrame:
    filas = []
    for fichero, p, q in (("trafos.csv", "p_hv_mw", "q_hv_mvar"), ("lineas.csv", "p_from_mw", "q_from_mvar")):
        df = pd.read_csv(diag / fichero).sort_values("hora")
        for nombre, g in df.groupby("nombre", sort=False):
            lp, cap, sn = carga_activa_con_signo(g.carga_pct, g[p], g[q], l_max)
            d, h = exceso_y_margen(lp, cap, sn)
            e_min, factible = sequent_peak(d, h, eta)
            fila = {"elemento": nombre, "sn_mva": round(sn, 3),
                    "horas_sobre_limite": int((d > 1e-9).sum()),
                    "exceso_mwh_anio": float(d.sum()), "recarga_util_mwh_anio": float(eta * h.sum()),
                    "p_min_mw": float(d.max()),
                    "e_min_mwh": e_min, "factible_algun_tamano": factible,
                    "horas_flujo_inverso_sobre_limite": int((lp < -cap - 1e-9).sum())}
            for h0 in h0s:
                imp, ed = prueba_diaria(d, h, eta, h0)
                fila[f"dias_imposibles_ciclo_diario_h{h0:02d}"] = imp
                fila[f"e_min_ciclo_diario_mwh_h{h0:02d}"] = ed
            filas.append(fila)
    out = pd.DataFrame(filas)
    return out[out.horas_sobre_limite > 0].reset_index(drop=True) if (out.horas_sobre_limite > 0).any() else out


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return "desconocido"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--anio", required=True, help="2030 o 2050")
    ap.add_argument("--diag", default=None, help="carpeta del diagnóstico (por defecto results/<anio>/sin_actuar_<anio>_anual/diagnostico)")
    ap.add_argument("--l-max", type=float, default=L_MAX)
    ap.add_argument("--eta", type=float, default=ETA_RT)
    a = ap.parse_args()
    diag = Path(a.diag or f"results/{a.anio}/sin_actuar_{a.anio}_anual/diagnostico")
    out_dir = Path("results/revision/B1")
    out_dir.mkdir(parents=True, exist_ok=True)
    res = analizar(diag, a.l_max, a.eta)
    csv = out_dir / f"energia_acumulada_{a.anio}.csv"
    res.round(3).to_csv(csv, index=False)
    meta = {"id": "B1", "anio": a.anio, "diagnostico": str(diag), "l_max_pct": a.l_max, "eta_rt": a.eta,
            "commit": _git_commit(), "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "nota": "post-proceso del diagnóstico AC; sin optimización (no aplica semilla ni gap)"}
    (out_dir / f"energia_acumulada_{a.anio}.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    pd.set_option("display.width", 220)
    print(res.round(2).to_string(index=False))
    print(f"\n-> {csv}")


if __name__ == "__main__":
    main()
