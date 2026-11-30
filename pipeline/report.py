"""Issue lists, one file per collector, the change log and a readable summary."""
from pathlib import Path

import pandas as pd

ENC = "utf-8-sig"  # so Khmer text opens correctly in Excel


def ai_readiness(clean, rules):
    """Clean places per province and category, compared with the AI minimum."""
    minimum = rules["ai_province_minimum"]
    rows = []
    for prov in rules["provinces"]:
        row = {"province": prov}
        ready = True
        for cat, need in minimum.items():
            have = int(((clean["province"] == prov) & (clean["category"] == cat)).sum())
            row[cat] = f"{have}/{need}"
            ready &= have >= need
        row["ready"] = "Yes" if ready else "No"
        rows.append(row)
    return pd.DataFrame(rows)


def _md_table(df):
    if df.empty:
        return "_none_\n"
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lines) + "\n"


def write_reports(result, rules, out_dir, source_name):
    out_dir = Path(out_dir)
    (out_dir / "issues_by_collector").mkdir(parents=True, exist_ok=True)
    issues, df, clean = result.issues, result.df, result.clean

    issues.to_csv(out_dir / "issues.csv", index=False, encoding=ENC)
    result.changelog.to_csv(out_dir / "changelog.csv", index=False, encoding=ENC)
    for name, part in issues.groupby("collected_by"):
        safe = "".join(ch for ch in str(name) if ch.isalnum() or ch in "-_ ") or "unknown"
        part.to_csv(out_dir / "issues_by_collector" / f"{safe}.csv", index=False, encoding=ENC)

    status = df["status"].value_counts() if "status" in df.columns else pd.Series(dtype=int)
    errors = issues[issues["severity"] == "error"]
    warnings = issues[issues["severity"] == "warning"]
    by_rule = (issues.groupby(["severity", "rule"]).size().reset_index(name="count")
               .sort_values(["severity", "count"], ascending=[True, False]))
    by_collector = (issues.pivot_table(index="collected_by", columns="severity", values="rule",
                                       aggfunc="count", fill_value=0).reset_index()
                    if not issues.empty else pd.DataFrame())

    lines = [
        "# Data cleaning summary",
        "",
        f"Source: `{source_name}`",
        "",
        "## Totals",
        f"- Rows read: {len(df)} (empty rows dropped: {result.dropped})",
        f"- Status: " + ", ".join(f"{k} {v}" for k, v in status.items()),
        f"- Places with errors: {errors['place_id'].nunique()}",
        f"- Errors: {len(errors)} · Warnings: {len(warnings)} · Warnings ignored: {result.ignored}",
        f"- Automatic fixes: {len(result.changelog)}",
        f"- **Exported to places_clean.csv: {len(clean)}** (Accepted and no errors)",
        "",
        "## AI readiness per province (clean places / minimum)",
        _md_table(ai_readiness(clean, rules)),
        "## Issues per collector",
        _md_table(by_collector),
        "## Issues per rule",
        _md_table(by_rule),
    ]
    if result.notes:
        lines += ["## Notes", *[f"- {n}" for n in result.notes], ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    return out_dir / "summary.md"
