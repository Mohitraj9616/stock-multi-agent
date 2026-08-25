"""Loads sectors.yaml so nothing else in the codebase hardcodes tickers or sectors."""

import yaml
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "sectors.yaml"


def load_config() -> dict:
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)


def get_sector_tickers(sector_key: str) -> list[str]:
    config = load_config()
    sector = config["sectors"].get(sector_key)
    if not sector:
        raise ValueError(f"Unknown sector: {sector_key}. Available: {list(config['sectors'].keys())}")
    return sector["tickers"]


def get_all_sectors() -> dict:
    config = load_config()
    return config["sectors"]


def get_scoring_weights() -> dict:
    config = load_config()
    return config["scoring"]
