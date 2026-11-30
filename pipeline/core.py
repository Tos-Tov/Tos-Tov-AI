"""Runs the cleaning steps in order. No files are written here (see export.py and report.py)."""
from dataclasses import dataclass, field

import pandas as pd

from .checks import ISSUE_COLUMNS, IssueList, run_row_checks
from .duplicates import run_duplicate_checks
from .export import select_clean
from .fix import run_fixes
from .outliers import run_outlier_checks


@dataclass
class Result:
    df: pd.DataFrame          # all rows after automatic fixes
    clean: pd.DataFrame       # rows that go to places_clean.csv
    issues: pd.DataFrame      # every problem found
    changelog: pd.DataFrame   # every automatic fix
    dropped: int = 0          # empty rows removed
    ignored: int = 0          # warnings skipped because of config/ignore.csv
    notes: list = field(default_factory=list)


def apply_ignore(issues, ignore):
    """Drop warnings listed in config/ignore.csv. Errors can never be ignored."""
    notes = []
    if ignore is None or ignore.empty or issues.empty:
        return issues, 0, notes
    keys = {(str(p).strip(), str(r).strip()) for p, r in zip(ignore["place_id"], ignore["rule"])}
    hit = issues.apply(lambda r: (str(r["place_id"]), r["rule"]) in keys, axis=1)
    for _, r in issues[hit & (issues["severity"] == "error")].iterrows():
        notes.append(f"ignore.csv lists place {r['place_id']} / {r['rule']}, but errors cannot be ignored")
    drop = hit & (issues["severity"] == "warning")
    return issues.loc[~drop], int(drop.sum()), notes


def sort_issues(issues):
    order = issues.assign(
        _sev=(issues["severity"] != "error").astype(int),
        _id=pd.to_numeric(issues["place_id"], errors="coerce"),
    )
    return order.sort_values(["_sev", "collected_by", "_id", "rule"]).drop(columns=["_sev", "_id"])


def clean_places(raw, rules, overrides=None, ignore=None):
    df, log, dropped, notes = run_fixes(raw, rules, overrides)

    missing_cols = [c for c in rules["required"] if c not in df.columns]
    if missing_cols:
        notes.append("Required columns not found in the sheet: " + ", ".join(missing_cols))
    for col in ("place_id", "status"):
        if col not in df.columns:
            notes.append(f"No '{col}' column: nothing can be exported. Check the header row")
            df[col] = ""

    issues = IssueList(rules)
    run_row_checks(df, rules, issues)
    run_duplicate_checks(df, rules, issues)
    run_outlier_checks(df, rules, issues)

    table = issues.to_frame()
    table, ignored, ignore_notes = apply_ignore(table, ignore)
    table = sort_issues(table)[ISSUE_COLUMNS].reset_index(drop=True)

    clean = select_clean(df, table)
    return Result(df, clean, table, log.to_frame(), dropped, ignored, notes + ignore_notes)
