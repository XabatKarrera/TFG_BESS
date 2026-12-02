"""Lectura de la configuración del proyecto y de los escenarios.

Un escenario se construye en dos capas:

1. ``config/defaults.yaml``: parámetros comunes (batería, costes, límites,
   linealización...).
2. ``config/scenarios/<nombre>.yaml``: solo lo propio del caso (qué red, qué
   perfiles, dónde está la FV, qué nudos son candidatos) y los valores comunes
   que quiera cambiar.

``load_scenario`` fusiona ambas capas en profundidad. Para que una errata no se
ignore en silencio, una clave del escenario que no exista en los valores por
defecto ni sea propia de un escenario produce un error con la ruta de la clave.
"""

from __future__ import annotations

import copy
import difflib
from pathlib import Path

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"
DEFAULTS_PATH = PROJECT_ROOT / "config" / "defaults.yaml"
SCENARIOS_DIR = PROJECT_ROOT / "config" / "scenarios"

# Claves que solo tienen sentido en un escenario y por eso no están en defaults.yaml.
# ``None`` = sección libre (no se comprueban sus subclaves); un conjunto = subclaves
# propias del escenario dentro de una sección que sí existe en defaults.yaml.
SCENARIO_ONLY_KEYS: dict[str, set[str] | None] = {
    "scenario": None,
    "network": None,
    "site": None,
    "profiles": None,           # ficheros CSV de demanda y precio
    "demand_growth": None,      # factor de crecimiento por categoría de carga
    "time": {"date"},
    "pv": {"buses", "new_total_mw"},
    "ev": None,                 # recarga de vehículo eléctrico (escenarios futuros)
    "heat_pump": None,          # bombas de calor residenciales (B10)
    "nueva_demanda": None,      # cliente nuevo con acceso firme o flexible (capacidad de acogida)
    "battery": {"candidate_buses"},
}

# Claves obligatorias tras la fusión (las que ningún valor por defecto puede dar).
REQUIRED_KEYS = [
    ("scenario", "name"),
    ("network", "folder"),
    ("time", "date"),
    ("site",),
    ("profiles", "load"),
    ("profiles", "price"),
    ("battery", "candidate_buses"),
]


class ScenarioConfigError(ValueError):
    """Error en el contenido de un escenario (clave desconocida, tipo o clave obligatoria)."""


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Load the project configuration from a YAML file."""
    with path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def deep_merge(base: dict, override: dict) -> dict:
    """Devuelve una copia de ``base`` con ``override`` encima.

    Los diccionarios se fusionan clave a clave; cualquier otro valor (números,
    textos y también listas) se sustituye entero. No modifica las entradas.
    """
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _check_override(defaults: dict, override: dict, source: Path) -> None:
    """Comprueba que el escenario solo use claves conocidas y respete los tipos."""
    for key, value in override.items():
        if key not in defaults:
            if key in SCENARIO_ONLY_KEYS:
                continue
            raise _unknown_key(key, list(defaults) + list(SCENARIO_ONLY_KEYS), key, source)

        default_section = defaults[key]
        if isinstance(default_section, dict):
            if not isinstance(value, dict):
                raise ScenarioConfigError(
                    f"{source.name}: '{key}' debe ser una sección (diccionario), no {type(value).__name__}."
                )
            own = SCENARIO_ONLY_KEYS.get(key) or set()
            for sub in value:
                if sub not in default_section and sub not in own:
                    raise _unknown_key(sub, list(default_section) + sorted(own), f"{key}.{sub}", source)
                if sub in default_section and (
                    isinstance(default_section[sub], dict) != isinstance(value[sub], dict)
                ):
                    raise ScenarioConfigError(
                        f"{source.name}: el tipo de '{key}.{sub}' no coincide con defaults.yaml."
                    )


def _unknown_key(key: str, valid: list[str], path: str, source: Path) -> ScenarioConfigError:
    hint = difflib.get_close_matches(key, valid, n=1)
    suggestion = f" ¿Quizá '{hint[0]}'?" if hint else ""
    return ScenarioConfigError(
        f"{source.name}: clave desconocida '{path}'.{suggestion} "
        f"Si es un parámetro nuevo, añádelo antes a config/defaults.yaml."
    )


def _check_required(scenario: dict, source: Path) -> None:
    missing = []
    for path in REQUIRED_KEYS:
        node = scenario
        for part in path:
            if not isinstance(node, dict) or part not in node:
                missing.append(".".join(path))
                break
            node = node[part]
    if missing:
        raise ScenarioConfigError(f"{source.name}: faltan claves obligatorias: {', '.join(missing)}.")


def _find_scenario(ref: str, here: Path, scenarios_dir: Path) -> Path | None:
    """Fichero de un escenario por nombre: primero en ``here``; si no, en cualquier subcarpeta
    de ``scenarios_dir`` (el nombre debe ser único). None si no existe."""
    fname = ref if ref.endswith(".yaml") else f"{ref}.yaml"
    local = Path(here) / fname
    if local.is_file():
        return local
    found = sorted(Path(scenarios_dir).rglob(Path(fname).name)) if Path(scenarios_dir).exists() else []
    if len(found) > 1:
        raise ScenarioConfigError(f"el escenario '{ref}' es ambiguo: {', '.join(str(f) for f in found)}.")
    return found[0] if found else None


def scenario_path(ref) -> Path:
    """Ruta de un escenario a partir de su ruta o de su nombre.

    Si la ruta existe se devuelve tal cual; si no, se busca el fichero por su nombre en
    config/scenarios y sus subcarpetas. Así las rutas antiguas (config/scenarios/x.yaml)
    siguen valiendo aunque el YAML se haya movido a una subcarpeta."""
    p = Path(ref)
    if p.is_file():
        return p
    found = _find_scenario(p.name if p.suffix == ".yaml" else str(ref), SCENARIOS_DIR, SCENARIOS_DIR)
    if found is None:
        raise FileNotFoundError(f"No se encuentra el escenario '{ref}' (ni en config/scenarios ni en sus subcarpetas).")
    return found


RESULTS_DIR = PROJECT_ROOT / "results"


def results_dir(name: str, root: Path | None = None) -> Path:
    """Carpeta de resultados de un escenario, con la misma estructura que config/scenarios.

    results_dir("sin_actuar_2030_anual_B10") -> results/2030/sensibilidades/sin_actuar_2030_anual_B10.
    Si esa carpeta no existe pero sí la plana antigua (results/<nombre>), devuelve la antigua,
    para leer resultados que aún no se han movido. ``root`` permite otra raíz (tests)."""
    root = Path(root) if root is not None else RESULTS_DIR
    try:
        rel = scenario_path(name).parent.resolve().relative_to(Path(SCENARIOS_DIR).resolve())
    except (FileNotFoundError, ValueError):
        rel = Path()
    nueva, plana = root / rel / name, root / name
    if not nueva.exists() and plana.exists():
        return plana
    return nueva


def _load_override(path: Path, defaults: dict, chain: tuple = ()) -> dict:
    """Valores propios de un escenario con la herencia resuelta (clave ``hereda``).

    Orden de fusión: defaults.yaml < padre (y sus padres) < hijo. Cada fichero se valida
    por separado contra defaults.yaml. Una variante necesita su propio scenario.name, para
    no escribir en la carpeta de resultados del padre."""
    path = Path(path).resolve()
    if path in chain:
        ruta = " -> ".join(p.name for p in chain + (path,))
        raise ScenarioConfigError(f"herencia circular: {ruta}.")
    override = load_config(path) or {}
    if not isinstance(override, dict):
        raise ScenarioConfigError(f"{path.name}: el escenario debe ser un diccionario YAML.")
    parent = override.pop("hereda", None)
    _check_override(defaults, override, path)
    if parent is None:
        return override
    if not isinstance(parent, str):
        raise ScenarioConfigError(f"{path.name}: 'hereda' debe ser el nombre de un escenario.")
    parent_path = _find_scenario(parent, path.parent, SCENARIOS_DIR)
    if parent_path is None:
        raise ScenarioConfigError(f"{path.name}: hereda: no se encuentra el escenario '{parent}'.")
    base = _load_override(parent_path, defaults, chain + (path,))
    own = (override.get("scenario") or {}).get("name")
    if not own or own == (base.get("scenario") or {}).get("name"):
        raise ScenarioConfigError(
            f"{path.name}: una variante (hereda: {parent}) necesita su propio scenario.name.")
    return deep_merge(base, override)


# Índice de precios de la red (revisión B8). En defaults.yaml los precios de la Orden IET/2660/2015
# están en € de 2015; ``reinforcement.price_index`` los lleva a € de 2025. Se aplica UNA vez, al
# cargar el escenario (marca ``reinforcement._price_index_applied``). El catálogo de cables (CSV)
# se escala aparte, en costes.load_cable_catalog. La batería (energía, potencia), la flexibilidad
# y los precios de mercado no se tocan; el coste fijo por emplazamiento sí (posición TI-102V).
PRICE_INDEXED_KEYS = {
    "reinforcement": ("trafo_capex_eur_per_mva", "trafo_om_eur_per_mva_year", "position_hv_eur", "position_mv_eur"),
    "costs": ("capex_fixed_eur_per_site",),
}
PRICE_INDEX_APPLIED = "_price_index_applied"


def apply_price_index(cfg: dict) -> dict:
    """Escala en ``cfg`` (in situ) los costes de la Orden IET por ``reinforcement.price_index``."""
    reinf = cfg.get("reinforcement")
    if not isinstance(reinf, dict) or reinf.get(PRICE_INDEX_APPLIED):
        return cfg
    f = float(reinf.get("price_index", 1.0))
    if not f > 0:
        raise ValueError(f"reinforcement.price_index debe ser > 0 (vale {f})")
    for section, keys in PRICE_INDEXED_KEYS.items():
        block = cfg.get(section)
        if not isinstance(block, dict):
            continue
        for key in keys:
            if block.get(key) is not None:
                block[key] = float(block[key]) * f
    reinf[PRICE_INDEX_APPLIED] = True
    return cfg


def load_scenario(path: Path, defaults_path: Path = DEFAULTS_PATH) -> dict:
    """Carga un escenario sobre los valores por defecto y devuelve el diccionario fusionado."""
    path, defaults_path = scenario_path(path), Path(defaults_path)
    defaults = load_config(defaults_path) or {}
    override = _load_override(path, defaults)
    scenario = deep_merge(defaults, override)
    _check_required(scenario, path)
    return apply_price_index(scenario)
