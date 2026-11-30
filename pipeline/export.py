"""Write the clean files used by the database and the AI."""
from pathlib import Path

import pandas as pd


def select_clean(df, issues):
    """Accepted places with no errors."""
    error_ids = set(issues.loc[issues["severity"] == "error", "place_id"])
    ok = (df["status"] == "Accepted") & ~df["place_id"].isin(error_ids)
    return df.loc[ok]


def place_vibes(clean, rules):
    vibe_ids = {v: i + 1 for i, v in enumerate(rules["vibes"])}
    rows = []
    for _, r in clean.iterrows():
        for v in [p.strip() for p in str(r.get("vibes", "")).split(",") if p.strip()]:
            if v in vibe_ids:
                rows.append({"place_id": r["place_id"], "vibe_id": vibe_ids[v], "vibe": v})
    return pd.DataFrame(rows, columns=["place_id", "vibe_id", "vibe"])


def write_clean(clean, rules, out_dir):
    """Write places_clean.csv and place_vibes.csv. Columns missing from the sheet are left empty."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    table = clean.copy()
    for col in rules["export_columns"]:
        if col not in table.columns:
            table[col] = ""
    table = table[rules["export_columns"]]
    table = table.sort_values("place_id", key=lambda s: pd.to_numeric(s, errors="coerce"))
    table.to_csv(out_dir / "places_clean.csv", index=False, encoding="utf-8-sig")
    place_vibes(clean, rules).to_csv(out_dir / "place_vibes.csv", index=False, encoding="utf-8-sig")
    return out_dir / "places_clean.csv"
