"""Tos Tov data cleaning: one command.

    python run_pipeline.py --csv data/raw/places_2026-11-30.csv
    python run_pipeline.py --sheet
    python run_pipeline.py --sheet --write-issues-tab

Outputs:
    data/clean/places_clean.csv, data/clean/place_vibes.csv   (for the database and the AI)
    data/reports/<date_time>/                                 (summary, issues, change log)
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

from pipeline.core import clean_places
from pipeline.export import write_clean
from pipeline.load import ROOT, load_config, load_ignore, load_overrides, read_places_csv, \
    read_places_sheet
from pipeline.report import write_reports


def main(argv=None):
    parser = argparse.ArgumentParser(description="Clean the Tos Tov places data.")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--csv", help="path to a CSV export of the places tab")
    src.add_argument("--sheet", action="store_true", help="download the places tab from Google Sheets")
    parser.add_argument("--write-issues-tab", action="store_true",
                        help="also write the issue list to the Issues tab (needs --sheet)")
    args = parser.parse_args(argv)

    rules, settings = load_config()
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")

    if args.sheet:
        raw = read_places_sheet(settings)
        raw_dir = ROOT / settings["raw_dir"]
        raw_dir.mkdir(parents=True, exist_ok=True)
        source = raw_dir / f"places_{stamp}.csv"
        raw.to_csv(source, index=False, encoding="utf-8-sig")
    else:
        source = Path(args.csv)
        if not source.exists():
            sys.exit(f"File not found: {source}")
        raw = read_places_csv(source)

    result = clean_places(raw, rules, load_overrides(), load_ignore())
    write_clean(result.clean, rules, ROOT / settings["clean_dir"])
    report_dir = ROOT / settings["reports_dir"] / stamp
    write_reports(result, rules, report_dir, source.name)

    if args.write_issues_tab:
        if not args.sheet:
            print("--write-issues-tab needs --sheet; Issues tab not updated")
        else:
            from pipeline.sheets import write_issues_tab
            write_issues_tab(settings, result.issues)
            print("Issues tab updated")

    errors = int((result.issues["severity"] == "error").sum())
    warnings = int((result.issues["severity"] == "warning").sum())
    print(f"Rows read: {len(result.df)}")
    print(f"Errors: {errors}   Warnings: {warnings}   Automatic fixes: {len(result.changelog)}")
    print(f"Exported: {len(result.clean)} places -> {settings['clean_dir']}/places_clean.csv")
    print(f"Report:   {report_dir.relative_to(ROOT)}/summary.md")
    for note in result.notes:
        print(f"Note: {note}")


if __name__ == "__main__":
    main()
