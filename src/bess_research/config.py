from pathlib import Path

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Load the project configuration from a YAML file."""
    with path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)
