"""IPC (revisión B8): pasa a € de 2025 los acciones.csv de la repotenciación ya calculados.

La repotenciación elige siempre el cable / trafo normalizado más pequeño que cumple el límite:
la elección no depende del precio. Con el índice de precios solo cambian las columnas en €,
que son lineales en el precio (capex, O&M y anualidad). Reescalar es, por tanto, exacto.

Uso (raíz del repo):
  python scripts/revision/ipc_acciones.py respaldar
  python scripts/revision/ipc_acciones.py comprobar <acciones.csv> [--red NUEVA --ref ESCENARIO_REFUERZO]
  python scripts/revision/ipc_acciones.py reescalar
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from bess_research.config import DEFAULTS_PATH, load_config, load_scenario

EUR = ["capex_eur", "om_eur_year", "anual_eur"]
ANTES = Path("results/revision/IPC/antes")
ATOL = 0.05          # €: los CSV guardan 2 decimales


def indice() -> float:
    return float(load_config(DEFAULTS_PATH)["reinforcement"]["price_index"])


def todos() -> list[Path]:
    return sorted(p for p in Path("results").rglob("repotenciacion/acciones.csv")
                  if not any(x in p.parts for x in ("archivo", "dia", "revision")))


def respaldo(p: Path) -> Path:
    return ANTES / p


def escalado(df: pd.DataFrame, f: float) -> pd.DataFrame:
    out = df.copy()
    for c in EUR:
        out[c] = (out[c].astype(float) * f).round(2)
    return out


def iguales(a: pd.DataFrame, b: pd.DataFrame) -> tuple[bool, str]:
    if list(a.columns) != list(b.columns) or len(a) != len(b):
        return False, "columnas o número de filas distintos"
    otras = [c for c in a.columns if c not in EUR]
    if not a[otras].astype(str).equals(b[otras].astype(str)):
        return False, "cambian las actuaciones (columnas no monetarias)"
    d = max(float(np.abs(a[c].astype(float) - b[c].astype(float)).max()) if len(a) else 0.0 for c in EUR)
    return d <= ATOL, f"máx. diferencia en € = {d:.3f}"


def cmd_respaldar(_):
    n = 0
    for p in todos():
        r = respaldo(p)
        if r.exists():
            continue
        r.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, r)
        n += 1
    print(f"respaldados {n} nuevos; total con copia: {sum(respaldo(p).exists() for p in todos())} de {len(todos())}")


def cmd_comprobar(a):
    p = Path(a.acciones)
    r = respaldo(p)
    if not r.exists():
        sys.exit(f"sin copia previa: {r} (lanza antes 'respaldar')")
    ok, msg = iguales(pd.read_csv(p), escalado(pd.read_csv(r), indice()))
    print(f"acciones: {'OK' if ok else 'DISTINTO'} ({msg})")
    if a.red:
        ref = Path(load_scenario(a.ref)["network"]["folder"])
        for f in ("line.csv", "trafo.csv"):
            x, y = pd.read_csv(Path(a.red) / f), pd.read_csv(ref / f)
            same = x.shape == y.shape and x.astype(str).equals(y.astype(str))
            print(f"red {f}: {'IGUAL' if same else 'DISTINTA'} a {ref}")
            ok = ok and same
    sys.exit(0 if ok else 1)


def cmd_reescalar(_):
    f = indice()
    hechos = ya = 0
    malos = []
    for p in todos():
        r = respaldo(p)
        if not r.exists():
            malos.append(f"{p}: sin copia previa")
            continue
        cur, base = pd.read_csv(p), pd.read_csv(r)
        if iguales(cur, escalado(base, f))[0]:
            ya += 1
        elif iguales(cur, base)[0]:
            escalado(base, f).to_csv(p, index=False)
            hechos += 1
        else:
            malos.append(f"{p}: no coincide ni con la copia ni con copia × {f}")
    print(f"índice {f}: reescalados {hechos}, ya en € de 2025 {ya}, problemas {len(malos)}")
    for m in malos:
        print("  -", m)
    sys.exit(1 if malos else 0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("respaldar").set_defaults(fn=cmd_respaldar)
    c = sub.add_parser("comprobar")
    c.add_argument("acciones")
    c.add_argument("--red", help="carpeta de la red reforzada recién generada")
    c.add_argument("--ref", help="escenario cuya network.folder es la red reforzada existente")
    c.set_defaults(fn=cmd_comprobar)
    sub.add_parser("reescalar").set_defaults(fn=cmd_reescalar)
    a = ap.parse_args()
    a.fn(a)
