"""Turn reference trips into the training table.

For every reference trip, list every candidate place in that province (attractions and
dining; hotels are not scored by the model), remove places that cost more than the daily
budget (same rule as the app), and make one row per trip x candidate place:

    trip_id | request columns | place_id | features... | picked (1 = in the human's trip, 0 = not)

Run (from the repo root):
    python -m ml.build_dataset                       # clean places only (normal use)
    python -m ml.build_dataset --include-drafts      # preview: also Draft places from the raw export

Reads:    data/raw/reference_trips.csv, data/raw/reference_trip_places.csv,
          data/clean/places_clean.csv  (or data/raw/places.csv with --include-drafts)
Produces: data/training/training_table_<date>.csv  (upload the snapshot to Drive)
          data/training/build_report_<date>.md     (what was dropped and why)
"""
import argparse
from datetime import date
from pathlib import Path

import pandas as pd

from ml.features import FEATURES, make_features, place_cost, province_medians, split_vibes, \
    to_number

ROOT = Path(__file__).resolve().parent.parent
SCORED = {"Attraction", "Restaurant or cafe"}       # hotels are chosen by rule, not scored
PICK_ROLES = {"attraction", "lunch", "dinner"}


# ---- loading --------------------------------------------------------------------------

def load_places(include_drafts=False):
    """Places that can be candidates. Normal use: the clean export (Accepted, no errors)."""
    if not include_drafts:
        places = pd.read_csv(ROOT / "data/clean/places_clean.csv", dtype=str,
                             keep_default_na=False, encoding="utf-8-sig")
        places["place_status"] = "Accepted"
        return places

    # Preview: every Accepted or Draft place after the automatic formatting fixes.
    from pipeline.fix import run_fixes
    from pipeline.load import load_config, read_places_csv
    rules, _ = load_config(ROOT)
    raw = read_places_csv(ROOT / "data/raw/places.csv")
    places, _, _, _ = run_fixes(raw, rules, None)
    places = places[places["status"].isin(["Accepted", "Draft"]) & (places["province"] != "")]
    return places.rename(columns={"status": "place_status"})


def load_trips(only_approved=False):
    trips = pd.read_csv(ROOT / "data/raw/reference_trips.csv", dtype=str, keep_default_na=False)
    stops = pd.read_csv(ROOT / "data/raw/reference_trip_places.csv", dtype=str,
                        keep_default_na=False)
    if only_approved:
        trips = trips[trips["review_status"].str.strip().str.lower() == "approved"]
    return trips, stops


def to_request(trip):
    """One reference trip row -> the same request shape the app sends."""
    budget = to_number(trip["budget_usd_total"])
    return {
        "province": trip["province"].strip(),
        "vibes": split_vibes(trip["vibe"]),
        "days": int(to_number(trip["days"], 1)),
        "travelers_local": int(to_number(trip["travelers_local"], 0)),
        "travelers_foreign": int(to_number(trip["travelers_foreign"], 0)),
        "budget_total": None if pd.isna(budget) else budget,
    }


def daily_budget(request):
    """Budget per day for activities and meals.

    TODO: subtract the hotel reserve once the team fixes that rule. Until then this is the
    loosest version of the budget rule (the whole budget split over the days).
    """
    if request["budget_total"] is None:
        return None
    return request["budget_total"] / max(request["days"], 1)


# ---- building -------------------------------------------------------------------------

def build(trips, stops, places):
    """Return (training_table, problems). problems = human picks that could not be used."""
    places = places[places["category"].isin(SCORED)].copy()
    medians = province_medians(places)
    rows, problems = [], []

    for _, trip in trips.iterrows():
        tid = trip["trip_id"]
        req = to_request(trip)
        picks = stops[(stops["trip_id"] == tid) & stops["role"].isin(PICK_ROLES)]
        picked_ids = set(picks["place_id"])
        limit = daily_budget(req)

        candidates = places[places["province"] == req["province"]]
        kept_ids = set()
        for _, place in candidates.iterrows():
            cost = place_cost(place, req)
            if limit is not None and cost > limit:
                if place["place_id"] in picked_ids:
                    problems.append((tid, place["place_id"], place["name_en"],
                                     f"over the daily budget (${cost:g} > ${limit:g})"))
                continue
            kept_ids.add(place["place_id"])
            rows.append({
                "trip_id": tid,
                "review_status": trip["review_status"],
                "province": req["province"],
                "request_vibes": trip["vibe"],
                "days": req["days"],
                "travelers_local": req["travelers_local"],
                "travelers_foreign": req["travelers_foreign"],
                "budget_usd_total": "" if req["budget_total"] is None else req["budget_total"],
                "place_id": place["place_id"],
                "name_en": place["name_en"],
                "category": place["category"],
                "place_status": place.get("place_status", ""),
                **make_features(place, req, medians),
                "cost_usd": round(cost, 2),
                "picked": int(place["place_id"] in picked_ids),
            })

        for _, s in picks.iterrows():
            if s["place_id"] in kept_ids:
                continue
            match = places[places["place_id"] == s["place_id"]]
            if match.empty:
                problems.append((tid, s["place_id"], s["place_name"],
                                 "not a candidate (not Accepted/clean, or not attraction/dining)"))
            elif match.iloc[0]["province"] != req["province"]:
                problems.append((tid, s["place_id"], s["place_name"],
                                 f"place is in {match.iloc[0]['province']}, trip is in {req['province']}"))

    table = pd.DataFrame(rows)
    problems = pd.DataFrame(problems, columns=["trip_id", "place_id", "place_name", "reason"])
    return table, problems.drop_duplicates()


def write_report(table, problems, trips, path, mode):
    per_trip = table.groupby("trip_id").agg(candidates=("picked", "size"), picked=("picked", "sum"))
    lines = [
        f"# Training table build ({date.today()})",
        "",
        f"- Mode: {mode}",
        f"- Trips: {len(trips)} (approved: {(trips['review_status'].str.lower() == 'approved').sum()})",
        f"- Rows: {len(table)}  ·  picked = 1: {int(table['picked'].sum())}  ·  picked = 0: "
        f"{int((table['picked'] == 0).sum())}",
        f"- Candidates per trip: {per_trip['candidates'].min()}–{per_trip['candidates'].max()} "
        f"(median {per_trip['candidates'].median():g})",
        f"- Features: {', '.join(FEATURES)}",
        f"- Empty feature columns: "
        + (", ".join(c for c in FEATURES if table[c].isna().all()) or "none"),
        "",
        f"## Human picks that could not be used ({len(problems)})",
        "",
    ]
    if problems.empty:
        lines.append("_none_")
    else:
        lines += ["| trip_id | place_id | place | reason |", "|---|---|---|---|"]
        lines += [f"| {r.trip_id} | {r.place_id} | {r.place_name} | {r.reason} |"
                  for r in problems.itertuples()]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the training table from reference trips.")
    parser.add_argument("--include-drafts", action="store_true",
                        help="preview: use Draft places too (from data/raw/places.csv)")
    parser.add_argument("--only-approved", action="store_true",
                        help="use only trips with review_status = approved")
    args = parser.parse_args(argv)

    places = load_places(args.include_drafts)
    trips, stops = load_trips(args.only_approved)
    table, problems = build(trips, stops, places)

    out = ROOT / "data/training"
    out.mkdir(parents=True, exist_ok=True)
    stamp = date.today().isoformat()
    suffix = "_preview" if args.include_drafts else ""
    table_path = out / f"training_table_{stamp}{suffix}.csv"
    table.to_csv(table_path, index=False, encoding="utf-8-sig")
    mode = "preview (Accepted + Draft places)" if args.include_drafts else "clean places only"
    write_report(table, problems, trips, out / f"build_report_{stamp}{suffix}.md", mode)

    print(f"Rows: {len(table)}   picked: {int(table['picked'].sum())}   "
          f"unusable picks: {len(problems)}")
    print(f"Saved: {table_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
