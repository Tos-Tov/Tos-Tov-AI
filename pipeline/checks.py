"""Row-by-row rules. Problems are only flagged here; people fix them in the sheet."""
import re

import pandas as pd

ISSUE_COLUMNS = ["place_id", "name_en", "collected_by", "status", "severity", "rule",
                 "column", "value", "how_to_fix"]


class IssueList:
    def __init__(self, rules):
        self.severity = rules["severity"]
        self.rows = []

    def add(self, row, rule, column, value, how_to_fix):
        self.rows.append({
            "place_id": row.get("place_id", ""),
            "name_en": row.get("name_en", ""),
            "collected_by": row.get("collected_by", "") or "(unknown)",
            "status": row.get("status", ""),
            "severity": self.severity.get(rule, "error"),
            "rule": rule,
            "column": column,
            "value": value,
            "how_to_fix": how_to_fix,
        })

    def to_frame(self):
        return pd.DataFrame(self.rows, columns=ISSUE_COLUMNS)


def to_float(value):
    try:
        return float(str(value).strip())
    except ValueError:
        return None


def is_blank(value):
    return str(value).strip() == ""


def checked_rows(df):
    """Rejected rows are skipped: they are kept in the sheet only as history."""
    if "status" not in df.columns:
        return df
    return df[df["status"] != "Rejected"]


def check_missing(df, rules, issues):
    for col in rules["required"]:
        if col not in df.columns:
            continue  # reported once as a note by core.py
        for _, row in checked_rows(df).iterrows():
            if is_blank(row[col]):
                issues.add(row, "missing_value", col, "", f"Fill in {col}")


def check_ids(df, rules, issues):
    if "place_id" not in df.columns:
        return
    ids = df["place_id"].str.strip()
    dup = ids[(ids != "") & ids.duplicated(keep=False)]
    for i in dup.index:
        issues.add(df.loc[i], "duplicate_id", "place_id", ids[i],
                   "Each place needs its own permanent ID. Give one of them a new ID")
    for i in ids.index:
        if ids[i] and not re.fullmatch(r"\d+", ids[i]):
            issues.add(df.loc[i], "duplicate_id", "place_id", ids[i],
                       "place_id must be a whole number")


def check_text(df, rules, issues):
    for col in rules.get("text_columns", []):
        if col not in df.columns:
            continue
        for _, row in checked_rows(df).iterrows():
            v = str(row[col]).strip()
            if v and to_float(v) is not None:
                issues.add(row, "text_looks_numeric", col, v,
                           "This is a number, not text. The value is probably in the wrong column")


def check_choices(df, rules, issues):
    choices = [
        ("category", set(rules["categories"]), "invalid_category"),
        ("province", set(rules["provinces"]), "invalid_province"),
        ("price_unit", set(rules["price_units"]), "invalid_unit"),
        ("status", set(rules["statuses"]), "invalid_status"),
    ]
    for col, allowed, rule in choices:
        if col not in df.columns:
            continue
        for _, row in checked_rows(df).iterrows():
            v = row[col]
            if not is_blank(v) and v not in allowed:
                issues.add(row, rule, col, v, f"Use one of: {', '.join(sorted(allowed))}")

    if {"category", "price_unit"} <= set(df.columns):
        expected = rules.get("unit_for_category", {})
        for _, row in checked_rows(df).iterrows():
            want = expected.get(row["category"])
            if want and row["price_unit"] in rules["price_units"] and row["price_unit"] != want:
                issues.add(row, "unit_category_mismatch", "price_unit", row["price_unit"],
                           f"A {row['category']} is usually priced '{want}'. Check it")


def check_coordinates(df, rules, issues):
    if not {"latitude", "longitude"} <= set(df.columns):
        return
    boxes = {p: v["box"] for p, v in rules["provinces"].items()}
    for _, row in checked_rows(df).iterrows():
        lat, lon = to_float(row["latitude"]), to_float(row["longitude"])
        bad = False
        for col, val in (("latitude", lat), ("longitude", lon)):
            if not is_blank(row[col]) and val is None:
                issues.add(row, "bad_coordinate", col, row[col], "Must be a decimal number, e.g. 13.4125")
                bad = True
        if bad or lat is None or lon is None:
            continue
        box = boxes.get(row.get("province"))
        if box and not (box[0] <= lat <= box[1] and box[2] <= lon <= box[3]):
            issues.add(row, "outside_province", "latitude/longitude", f"{lat:g}, {lon:g}",
                       f"Point is outside {row['province']}. Check the coordinates or the province "
                       "(latitude and longitude may be swapped)")


def check_prices(df, rules, issues):
    cfg = rules["checks"]
    cols = [c for c in rules["price_columns"] if c in df.columns]
    for _, row in checked_rows(df).iterrows():
        values = {}
        for col in cols:
            if is_blank(row[col]):
                continue
            f = to_float(row[col])
            if f is None:
                issues.add(row, "price_not_number", col, row[col], "Use a number in USD, e.g. 2.5")
            elif f < 0:
                issues.add(row, "negative_price", col, row[col], "Prices cannot be negative")
            else:
                values[col] = f
        for who in ("local", "foreigner"):
            lo, hi = values.get(f"price_{who}_min"), values.get(f"price_{who}_max")
            if lo is None or hi is None:
                continue
            if lo > hi:
                issues.add(row, "price_min_above_max", f"price_{who}_min", f"{lo:g} > {hi:g}",
                           "Min price is higher than max price. Swap or fix them")
            elif who == "foreigner" and lo > 0 and hi > lo * cfg["wide_range_ratio"] \
                    and hi - lo > cfg["wide_range_min_gap"]:
                issues.add(row, "wide_price_range", f"price_{who}_max", f"{lo:g} - {hi:g}",
                           "Very wide range. Prices should be the entry fee only. Check it")


def check_vibes(df, rules, issues):
    if "vibes" not in df.columns:
        return
    allowed = set(rules["vibes"])
    for _, row in checked_rows(df).iterrows():
        for v in [p.strip() for p in str(row["vibes"]).split(",") if p.strip()]:
            if v not in allowed:
                issues.add(row, "invalid_vibe", "vibes", v,
                           "Use only the 10 vibes, or add a mapping in config/rules.yaml (vibe_map)")


def check_landmark_tier(df, rules, issues):
    if "landmark_tier" not in df.columns:
        return
    for _, row in checked_rows(df).iterrows():
        v = str(row["landmark_tier"]).strip()
        if v and v not in {"1", "2", "3"}:
            issues.add(row, "invalid_landmark_tier", "landmark_tier", v,
                       "Use 1 (minor), 2 (province highlight) or 3 (national icon)")


def check_sources(df, rules, issues):
    if not {"sources", "verified"} <= set(df.columns):
        return
    cfg = rules["checks"]
    generic = {g.lower() for g in cfg["generic_sources"]}
    for _, row in checked_rows(df).iterrows():
        if row["verified"] != "Yes":
            continue
        parts = [p.strip().lower() for p in str(row["sources"]).split(";") if p.strip()]
        if len(parts) < cfg["min_sources"] or all(p in generic for p in parts):
            issues.add(row, "weak_sources", "sources", row["sources"],
                       f"Verified = Yes needs {cfg['min_sources']} sources, not only maps, "
                       "search or social media. Add an official or review source")


def run_row_checks(df, rules, issues):
    check_ids(df, rules, issues)
    check_missing(df, rules, issues)
    check_text(df, rules, issues)
    check_choices(df, rules, issues)
    check_coordinates(df, rules, issues)
    check_prices(df, rules, issues)
    check_vibes(df, rules, issues)
    check_landmark_tier(df, rules, issues)
    check_sources(df, rules, issues)
