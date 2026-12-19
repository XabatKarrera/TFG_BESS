"""B13 (revisión EPSR): robustez frente al año de los datos y a la semilla del Monte Carlo del VE.

Variantes (sufijo de comparacion: _anual_<tag>):
  a24: perfiles REE 2024 (8760 h, sin el 29-02), precio OMIE 2024 e irradiancia Euskalmet 2024 (posiciones de 2025)
  s1, s2: recarga del VE con las semillas 1 y 2 (la del artículo es la 42); datos de 2025.

Uso (raíz del repo):
    python scripts/revision/b13_preparar.py fase1   # base_2025_<tag> y sin_actuar_<año>_anual_<tag>
    #   repotenciación de sin_actuar_<año>_anual_<tag> → networks/<año>/cigre_mv_<año>_<tag>_refuerzo
    python scripts/revision/b13_preparar.py fase2   # redes de solo trafos, refuerzo y los 4 MILP por variante
Cada YAML solo cambia lo heredado: la carga y el precio se toman del padre y se sustituyen por los de la variante.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import yaml

from bess_research.config import load_scenario

CFG = Path("config/scenarios")
RED_BASE = "networks/cigre_mv"
VARIANTES = {
    "a24": ("perfiles REE, precio OMIE e irradiancia Euskalmet de 2024 (reubicada en las posiciones horarias de 2025)", {
        "profiles/perfil_2025_anual.csv": "profiles/perfil_2024_anual.csv",
        "profiles/perfil_cargado_2025_anual.csv": "profiles/perfil_cargado_2024_anual.csv",
        "data/omie/precio_es_2025_perfil.csv": "data/omie/precio_es_2024_perfil.csv",
        "data/euskalmet/ghi_C03A_2025_horaria_utc.csv": "data/euskalmet/ghi_C03A_2024_horaria_utc_pos2025.csv"}),
    "s1": ("Monte Carlo del VE con la semilla 1 (datos de 2025)", {
        "profiles/perfil_cargado_2025_anual.csv": "profiles/perfil_cargado_2025_anual_s1.csv"}),
    "s2": ("Monte Carlo del VE con la semilla 2 (datos de 2025)", {
        "profiles/perfil_cargado_2025_anual.csv": "profiles/perfil_cargado_2025_anual_s2.csv"}),
}


def red_refuerzo(a: str, tag: str) -> str:
    return f"networks/{a}/cigre_mv_{a}_{tag}_refuerzo"


def red_trafos(a: str, tag: str) -> str:
    return f"networks/{a}/cigre_mv_{a}_{tag}_solo_trafos"


def perfiles(hereda: str, tag: str) -> dict:
    """Ficheros de profiles heredados que cambian en la variante."""
    mapa = VARIANTES[tag][1]
    p = load_scenario(hereda).get("profiles", {}) or {}
    out = {k: mapa[v] for k, v in p.items() if isinstance(v, str) and v in mapa}
    for v in out.values():
        assert Path(v).is_file(), f"falta el fichero de la variante {tag}: {v}"
    return out


def irradiancia(hereda: str, tag: str) -> dict:
    """pv.irradiance_file heredado, si la variante tiene otro fichero."""
    mapa = VARIANTES[tag][1]
    v = (load_scenario(hereda).get("pv", {}) or {}).get("irradiance_file")
    if isinstance(v, str) and v in mapa:
        assert Path(mapa[v]).is_file(), f"falta el fichero de la variante {tag}: {mapa[v]}"
        return {"irradiance_file": mapa[v]}
    return {}


def escribir(f: Path, hereda: str, nombre: str, tag: str, red: str | None = None,
             milp: bool = False, exigir_carga: bool = True) -> None:
    over = {"hereda": hereda, "scenario": {"name": nombre}}
    if red:
        over["network"] = {"folder": red}
    prof = perfiles(hereda, tag)
    if exigir_carga and "load" not in prof:
        sys.exit(f"{nombre}: la carga que hereda de {hereda} no tiene versión {tag}")
    if prof:
        over["profiles"] = prof
    irr = irradiancia(hereda, tag)
    if irr:
        over["pv"] = irr
        prof = {**prof, **irr}
    if milp:
        over["solver"] = {"compare_gurobi": False}
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"# B13 ({tag}): {VARIANTES[tag][0]}.\n"
                 + yaml.safe_dump(over, allow_unicode=True, sort_keys=False), encoding="utf-8")
    sc = load_scenario(f)                      # valida el YAML contra defaults.yaml
    assert sc["scenario"]["name"] == nombre
    print(f, "|", prof or "(sin cambios de perfil)")


def fase1() -> None:
    for tag in VARIANTES:
        escribir(CFG / "2025" / f"base_2025_{tag}.yaml", "base_2025", f"base_2025_{tag}", tag, exigir_carga=False)
        for a in ("2030", "2050"):
            escribir(CFG / a / "sensibilidades" / f"sin_actuar_{a}_anual_{tag}.yaml", f"sin_actuar_{a}_anual",
                     f"sin_actuar_{a}_anual_{tag}", tag)


def fase2() -> None:
    for tag in VARIANTES:
        for a in ("2030", "2050"):
            refz = Path(red_refuerzo(a, tag))
            assert (refz / "trafo.csv").exists(), f"falta la repotenciación de {a} {tag}: {refz}"
            out = Path(red_trafos(a, tag))
            if out.exists():
                shutil.rmtree(out)
            shutil.copytree(RED_BASE, out)
            shutil.copy(refz / "trafo.csv", out / "trafo.csv")   # solo los trafos reforzados
            escribir(CFG / a / "sensibilidades" / f"refuerzo_{a}_anual_{tag}.yaml", f"refuerzo_{a}_anual",
                     f"refuerzo_{a}_anual_{tag}", tag, red=str(refz))
        s = CFG / "2030" / "sensibilidades"
        escribir(s / f"baterias_plano_2030_anual_{tag}.yaml", "baterias_plano_2030_anual",
                 f"baterias_plano_2030_anual_{tag}", tag, milp=True)
        escribir(s / f"baterias_2030_anual_{tag}.yaml", "baterias_2030_anual", f"baterias_2030_anual_{tag}", tag, milp=True)
        escribir(s / f"baterias_hibrido_2030_anual_{tag}.yaml", "baterias_hibrido_2030_anual",
                 f"baterias_hibrido_2030_anual_{tag}", tag, red=red_trafos("2030", tag), milp=True)
        escribir(CFG / "2050" / "sensibilidades" / f"flex_hibrido_2050_anual_{tag}_p25.yaml", "flex_hibrido_2050_anual_p25",
                 f"flex_hibrido_2050_anual_{tag}_p25", tag, red=red_trafos("2050", tag), milp=True)


if __name__ == "__main__":
    {"fase1": fase1, "fase2": fase2}[sys.argv[1]]()
