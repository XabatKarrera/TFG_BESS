"""B4 (revisión EPSR): sensibilidad N-1 de la subestación (fallo de un trafo).

Pasos (raíz del repo):
    python scripts/revision/b4_n1.py redes      # networks/<año>/b4/<plan>_<variante>_sin_<trafo>/ + YAML
    for f in config/scenarios/20*/sensibilidades/b4_*.yaml; do python -m bess_research.diagnostico --scenario $f; done
    python scripts/revision/b4_n1.py resumen    # results/revision/B4/n1.csv (+ .json)

Contingencia: un trafo de la subestación fuera de servicio. Dos formas de reponer el servicio:
  - enlaces:     se cierran los interruptores de enlace S1, S2 y S3 de CIGRE MV (lo que pide la revisión);
  - acoplador:   se cierra un acoplador entre las barras de MT de los dos trafos (práctica de subestación;
                 el trafo que queda alimenta toda la carga y los enlaces siguen abiertos).
Planes: sin actuar y refuerzo de 2030 y 2050.
Resumen por caso y elemento: horas convergidas, carga máxima y horas > 80 / 100 / 120 % (solo horas
convergidas) y tensión mínima de MT.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from bess_research.config import load_scenario, results_dir

CFG = Path("config/scenarios")
ENLACES = ("S1", "S2", "S3")
PLANES = {"sin_actuar": "sin_actuar_{a}_anual", "refuerzo": "refuerzo_{a}_anual"}
VARIANTES = ("enlaces", "acoplador")


def yaml_de(nombre: str) -> Path:
    return sorted(CFG.rglob(f"{nombre}.yaml"))[0]


def leer(f: Path) -> pd.DataFrame:
    df = pd.read_csv(f)
    return df.set_index(df.columns[0]) if df.columns[0] == "index" or df.columns[0].startswith("Unnamed") else df


def guardar(df: pd.DataFrame, f: Path) -> None:
    df.to_csv(f, index=df.index.name is not None)


def casos():
    for a in ("2030", "2050"):
        for plan, plantilla in PLANES.items():
            base = plantilla.format(a=a)
            src = Path(load_scenario(yaml_de(base))["network"]["folder"])
            for t in leer(src / "trafo.csv")["name"].astype(str):
                slug = t.replace("Trafo ", "T").replace("-", "")
                for v in VARIANTES:
                    yield a, plan, base, src, t, v, f"b4_{a}_{plan}_{v}_sin_{slug}"


def redes() -> None:
    for a, plan, base, src, trafo, var, nombre in casos():
        out = Path("networks") / a / "b4" / nombre.removeprefix(f"b4_{a}_")
        if out.exists():
            shutil.rmtree(out)
        shutil.copytree(src, out)
        tr = leer(out / "trafo.csv")
        assert (tr["name"] == trafo).sum() == 1
        tr.loc[tr["name"] == trafo, "in_service"] = False
        guardar(tr, out / "trafo.csv")
        sw = leer(out / "switch.csv")
        if var == "enlaces":
            m = sw["name"].astype(str).isin(ENLACES)
            assert m.sum() == len(ENLACES), f"{out}: no encuentro los enlaces {ENLACES}"
            sw.loc[m, "closed"] = True
        else:
            lv = [int(x) for x in leer(src / "trafo.csv")["lv_bus"]]
            assert len(lv) == 2, "se esperan dos trafos de subestación"
            fila = {c: "" for c in sw.columns}
            fila.update(bus=lv[0], element=lv[1], et="b", type="CB", closed=True, name="Acoplador MT", z_ohm=0.0)
            nuevo = pd.DataFrame([fila], index=pd.Index([int(sw.index.max()) + 1], name=sw.index.name))
            sw = pd.concat([sw, nuevo])
        guardar(sw, out / "switch.csv")
        f = CFG / a / "sensibilidades" / f"{nombre}.yaml"
        f.write_text(f"# B4: N-1 de {base}: {trafo} fuera de servicio; reposición por {var}.\n"
                     f"hereda: {base}\nscenario:\n  name: {nombre}\nnetwork:\n  folder: {out.as_posix()}\n", encoding="utf-8")
        print(f, "→", out)


def resumen() -> None:
    filas = []
    for a, plan, base, src, trafo, var, nombre in casos():
        d = results_dir(nombre) / "diagnostico"
        if not (d / "horas.csv").exists():
            print("falta", nombre); continue
        h = pd.read_csv(d / "horas.csv")
        conv = h.convergido.astype(bool) if "convergido" in h else pd.Series(True, index=h.index)
        horas_ok = set(h.loc[conv, h.columns[0]]) if h.columns[0] == "hora" else None
        for fich, col in (("trafos.csv", "trafo"), ("lineas.csv", "linea")):
            x = pd.read_csv(d / fich)
            if horas_ok is not None:
                x = x[x.hora.isin(horas_ok)]
            for n, g in x.groupby("nombre"):
                c = g.carga_pct.fillna(0.0)
                if c.max() <= 0:
                    continue
                filas.append(dict(anio=a, plan=plan, variante=var, fuera=trafo, elemento=n, tipo=col,
                                  horas_convergidas=int(conv.sum()), carga_max_pct=round(float(c.max()), 1),
                                  horas_80=int((c > 80).sum()), horas_100=int((c > 100).sum()),
                                  horas_120=int((c > 120).sum()),
                                  vmin_mt_pu=round(float(h.loc[conv].filter(like="v_min").min().min()), 4)))
    t = pd.DataFrame(filas)
    out = Path("results/revision/B4")
    out.mkdir(parents=True, exist_ok=True)
    t.to_csv(out / "n1.csv", index=False)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    (out / "n1.json").write_text(json.dumps(dict(commit=commit, fecha=datetime.now().isoformat(timespec="seconds"),
                                                 enlaces=ENLACES, variantes=VARIANTES), indent=2))
    pd.set_option("display.width", 220)
    peor = t.sort_values("carga_max_pct", ascending=False).groupby(["anio", "plan", "variante", "fuera"]).head(2)
    print(peor.sort_values(["variante", "anio", "plan", "fuera", "carga_max_pct"],
                           ascending=[True, True, True, True, False]).to_string(index=False))


if __name__ == "__main__":
    {"redes": redes, "resumen": resumen}[sys.argv[1]]()
