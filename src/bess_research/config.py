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


def load_scenario(path: Path, defaults_path: Path = DEFAULTS_PATH) -> dict:
    """Carga un escenario sobre los valores por defecto y devuelve el diccionario fusionado."""
    path, defaults_path = Path(path), Path(defaults_path)
    defaults = load_config(defaults_path) or {}
    override = load_config(path) or {}
    if not isinstance(override, dict):
        raise ScenarioConfigError(f"{path.name}: el escenario debe ser un diccionario YAML.")
    _check_override(defaults, override, path)
    scenario = deep_merge(defaults, override)
    _check_required(scenario, path)
    return scenario
