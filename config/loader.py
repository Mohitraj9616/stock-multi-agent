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


def get_scoring_weights(sector_key: str = None) -> dict:
    """
    Returns the weight dict + shortlist config for a sector.
    If sector_key is given, resolves that sector's `scoring_profile`
    (falling back to `default_profile` if the sector doesn't specify one).
    If sector_key is omitted, returns the default profile's weights.
    """
    config = load_config()
    scoring_config = config["scoring"]
    profiles = scoring_config["profiles"]

    profile_name = scoring_config["default_profile"]
    if sector_key:
        sector = config["sectors"].get(sector_key)
        if sector and "scoring_profile" in sector:
            profile_name = sector["scoring_profile"]

    weights = profiles.get(profile_name, profiles[scoring_config["default_profile"]])

    return {
        "weights": weights,
        "profile_used": profile_name,
        "shortlist": scoring_config["shortlist"],
        "shortlist_threshold": scoring_config["shortlist_threshold"],  # legacy, used only in "threshold" mode
    }
