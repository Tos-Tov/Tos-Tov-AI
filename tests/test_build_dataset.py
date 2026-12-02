import math

import pandas as pd

from ml.build_dataset import build
from ml.features import make_features, place_cost


def place(pid, name, category="Attraction", vibes="Cultural", tier="2", local="0", foreign="5"):
    return {"place_id": pid, "name_en": name, "category": category, "province": "Kampot",
            "vibes": vibes, "landmark_tier": tier, "price_local_min": local,
            "price_foreigner_min": foreign, "place_status": "Accepted"}


PLACES = pd.DataFrame([
    place("1", "Museum"), place("2", "Bokor", vibes="Nature, Scenic", tier="3"),
    place("3", "Cafe", category="Restaurant or cafe", vibes="Cozy", local="4", foreign="4"),
    place("4", "Fancy", category="Restaurant or cafe", vibes="Foodie", local="90", foreign="90"),
    place("5", "Hotel", category="Hotel", vibes="Peaceful"),
])
TRIPS = pd.DataFrame([{"trip_id": "1", "province": "Kampot", "vibe": "Nature, Cultural", "days": "1",
                       "travelers_local": "2", "travelers_foreign": "0", "budget_usd_total": "50",
                       "review_status": "approved"}])
STOPS = pd.DataFrame([
    {"trip_id": "1", "day": "1", "order_in_day": "0", "role": "hotel", "place_id": "5", "place_name": "Hotel"},
    {"trip_id": "1", "day": "1", "order_in_day": "1", "role": "attraction", "place_id": "2", "place_name": "Bokor"},
    {"trip_id": "1", "day": "1", "order_in_day": "2", "role": "lunch", "place_id": "3", "place_name": "Cafe"},
])


def test_one_row_per_candidate_and_labels():
    table, problems = build(TRIPS, STOPS, PLACES)
    # hotel not scored; Fancy ($180 for 2 locals) is over the $50 daily budget
    assert set(table["place_id"]) == {"1", "2", "3"}
    assert dict(zip(table["place_id"], table["picked"])) == {"1": 0, "2": 1, "3": 1}
    assert problems.empty


def test_pick_over_budget_is_reported():
    stops = pd.concat([STOPS, pd.DataFrame([{"trip_id": "1", "day": "1", "order_in_day": "3",
                                             "role": "dinner", "place_id": "4", "place_name": "Fancy"}])])
    _, problems = build(TRIPS, stops, PLACES)
    assert list(problems["place_id"]) == ["4"] and "budget" in problems.iloc[0]["reason"]


def test_features_and_cost():
    req = {"vibes": {"Nature", "Cultural"}, "travelers_local": 2, "travelers_foreign": 1}
    f = make_features(place("2", "Bokor", vibes="Nature, Scenic", tier="3"), req,
                      {("Kampot", "Attraction"): 5.0})
    assert f["vibe_any_match"] == 1 and f["vibe_overlap"] == 0.5 and f["landmark_tier"] == 3
    assert f["price_rel"] == 1.0 and math.isnan(f["visit_duration_min"])
    assert place_cost(place("3", "Cafe", local="4", foreign="6"), req) == 14
