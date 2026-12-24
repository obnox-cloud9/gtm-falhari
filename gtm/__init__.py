"""Go-to-market analytics for a direct-ordering chatbot."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_config(path=ROOT / "config" / "assumptions.yaml") -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)
