"""Read the config files and the places data (from a CSV export or the Google Sheet)."""
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_config(root=ROOT):
    root = Path(root)
    rules = load_yaml(root / "config" / "rules.yaml")
    settings = load_yaml(root / "config" / "settings.yaml")
    return rules, settings


def _read_table(path, columns):
    """Read a small config CSV; return an empty table with the right columns if missing."""
    path = Path(path)
    if not path.exists():
        return pd.DataFrame(columns=columns)
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    for c in columns:
        if c not in df.columns:
            df[c] = ""
    return df[columns]


def load_overrides(root=ROOT):
    return _read_table(Path(root) / "config" / "overrides.csv",
                       ["place_id", "column", "new_value", "reason", "added_by"])


def load_ignore(root=ROOT):
    return _read_table(Path(root) / "config" / "ignore.csv",
                       ["place_id", "rule", "reason", "checked_by"])


def read_places_csv(path):
    """Read a CSV export of the places tab. Every value is kept as text."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def read_places_sheet(settings, root=ROOT):
    """Download the places tab with the service account (see README)."""
    import gspread  # imported here so CSV mode works without it

    key_file = Path(root) / settings["service_account_file"]
    if not key_file.exists():
        raise FileNotFoundError(
            f"Service account key not found at {key_file}. See README: Connect to Google Sheets.")
    client = gspread.service_account(filename=str(key_file))
    ws = client.open_by_key(settings["sheet_id"]).worksheet(settings["places_worksheet"])
    values = ws.get_all_values()
    if not values:
        return pd.DataFrame()
    header, rows = values[0], values[1:]
    width = len(header)
    rows = [r + [""] * (width - len(r)) for r in rows]
    return pd.DataFrame([r[:width] for r in rows], columns=header, dtype=str)
