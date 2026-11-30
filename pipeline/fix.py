"""Automatic fixes for simple formatting. Every change is written to the change log.

Only formatting is fixed here. Anything that needs a decision (prices, duplicates,
coordinates, sources) is left alone and flagged by the checks instead.
"""
import re

import pandas as pd

LOG_COLUMNS = ["place_id", "column", "old_value", "new_value", "rule"]


class ChangeLog:
    def __init__(self):
        self.rows = []

    def add(self, place_id, column, old, new, rule):
        self.rows.append({"place_id": place_id, "column": column,
                          "old_value": old, "new_value": new, "rule": rule})

    def to_frame(self):
        return pd.DataFrame(self.rows, columns=LOG_COLUMNS)


def _key(text):
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def _alias_lookup(mapping):
    """{canonical: [aliases]} -> {alias_or_canonical_lowercase: canonical}"""
    lookup = {}
    for canonical, aliases in mapping.items():
        lookup[_key(canonical)] = canonical
        for a in aliases or []:
            lookup[_key(a)] = canonical
    return lookup


def rename_columns(df, rules):
    """Trim header names and apply column_map. Returns (df, notes)."""
    notes = []
    mapping = rules.get("column_map", {}) or {}
    new_cols, keep = [], []
    for col in df.columns:
        trimmed = str(col).strip()
        if re.fullmatch(r"Unnamed: \d+", trimmed):
            trimmed = ""
        target = mapping.get(trimmed, trimmed)
        if target == "" or target in new_cols:
            # blank or repeated header: column is ignored
            if any(str(v).strip() for v in df[col]):
                notes.append(f"Column '{col}' ignored (blank or repeated header)")
            new_cols.append(f"__ignored_{len(new_cols)}")
            continue
        if target != col:
            notes.append(f"Column '{col}' read as '{target}'")
        new_cols.append(target)
        keep.append(target)
    df = df.copy()
    df.columns = new_cols
    return df[keep], notes


def drop_empty_rows(df):
    blank = df.apply(lambda r: all(str(v).strip() == "" for v in r), axis=1)
    return df.loc[~blank].reset_index(drop=True), int(blank.sum())


def apply_overrides(df, overrides, log):
    """Apply config/overrides.csv. Returns notes for overrides that could not be applied."""
    notes = []
    if overrides is None or overrides.empty or "place_id" not in df.columns:
        return notes
    ids = df["place_id"].astype(str).str.strip()
    for _, o in overrides.iterrows():
        pid, col = str(o["place_id"]).strip(), str(o["column"]).strip()
        if not pid:
            continue
        if col not in df.columns:
            notes.append(f"overrides.csv: column '{col}' does not exist (place {pid})")
            continue
        hit = ids == pid
        if not hit.any():
            notes.append(f"overrides.csv: place {pid} not found")
            continue
        for i in df.index[hit]:
            old = df.at[i, col]
            if old != o["new_value"]:
                df.at[i, col] = o["new_value"]
                log.add(pid, col, old, o["new_value"], f"override: {o['reason']}")
    return notes


# ---- single-value fixers: each returns the fixed value ------------------------------

def fix_spaces(value):
    return re.sub(r"[ \t ]+", " ", str(value)).strip()


def fix_number(value):
    """'$5' -> '5', '5.0' -> '5', '13,05' -> '13.05', '103.87°' -> '103.87'."""
    v = str(value).strip()
    if v == "":
        return v
    v = re.sub(r"(?i)usd|us\$|\$|°", "", v).replace(" ", "")
    if re.fullmatch(r"-?\d+,\d+", v):
        v = v.replace(",", ".")
    try:
        f = float(v)
        return str(int(f)) if f.is_integer() else v
    except ValueError:
        return str(value).strip()


def fix_choice(value, lookup):
    return lookup.get(_key(value), value) if str(value).strip() else value


def fix_yes_no(value):
    k = _key(value)
    if k in {"yes", "y", "true", "1"}:
        return "Yes"
    if k in {"no", "n", "false", "0"}:
        return "No"
    return value


def fix_vibes(value, vibes, vibe_map):
    if not str(value).strip():
        return value
    known = {v.lower(): v for v in vibes}
    mapped = {k.lower(): v for k, v in (vibe_map or {}).items()}
    out = []
    for part in re.split(r"[,;/|]", str(value)):
        p = _key(part)
        if not p:
            continue
        name = known.get(p) or mapped.get(p) or part.strip()
        if name not in out:
            out.append(name)
    return ", ".join(out)


def fix_sources(value):
    parts = [fix_spaces(p) for p in re.split(r"[,;]", str(value))]
    return "; ".join(p for p in parts if p)


def run_fixes(raw, rules, overrides):
    """Rename columns, drop empty rows, apply overrides, then fix formatting.

    Returns (df, change_log, dropped_rows, notes).
    """
    log = ChangeLog()
    df, notes = rename_columns(raw, rules)
    df = df.fillna("").astype(str)
    df, dropped = drop_empty_rows(df)
    notes += apply_overrides(df, overrides, log)

    categories = _alias_lookup(rules["categories"])
    units = _alias_lookup(rules["price_units"])
    statuses = _alias_lookup(rules["statuses"])
    provinces = _alias_lookup({p: v.get("aliases", []) for p, v in rules["provinces"].items()})
    numeric = set(rules["price_columns"]) | {"latitude", "longitude", "landmark_tier",
                                              "visit_duration_min", "place_id"}

    fixers = []  # (column, function, rule name)
    for col in df.columns:
        fixers.append((col, fix_spaces, "trim_spaces"))
    fixers += [
        ("category", lambda v: fix_choice(v, categories), "category_spelling"),
        ("price_unit", lambda v: fix_choice(v, units), "unit_spelling"),
        ("status", lambda v: fix_choice(v, statuses), "status_spelling"),
        ("province", lambda v: fix_choice(v, provinces), "province_spelling"),
        ("verified", fix_yes_no, "yes_no"),
        ("vibes", lambda v: fix_vibes(v, rules["vibes"], rules.get("vibe_map")), "vibe_mapping"),
        ("sources", fix_sources, "source_separators"),
    ]
    fixers += [(c, fix_number, "number_format") for c in numeric]

    ids = df["place_id"] if "place_id" in df.columns else pd.Series([""] * len(df))
    for col, func, rule in fixers:
        if col not in df.columns:
            continue
        for i in df.index:
            old = df.at[i, col]
            new = func(old)
            if new != old:
                df.at[i, col] = new
                log.add(ids[i], col, old, new, rule)
    return df, log, dropped, notes
