"""Shared feature function: place + user request -> numbers the model can read.

IMPORTANT: training (build_dataset.py) AND the live service (service/app.py) both use
this file. If it changes, retrain the model. Change it only through a pull request.

Features (agreed 9 Nov, budget removed 30 Nov):
  - vibe_any_match     1 if the place has any requested vibe, else 0
  - vibe_overlap       share of requested vibes the place has (0-1)
  - landmark_tier      1-3 (3 = national icon, 2 = province highlight, 1 = minor)
  - visit_duration_min (empty until the column exists in the sheet)
  - price_rel          (optional) place price / median price of the same category in the
                       province. In training, the medians must come from the training fold only.

Budget is NOT a model feature. It is a rule: places costing more than the daily budget are
removed from the candidates before scoring, in training (build_dataset.py) and in the app
(service/app.py) alike. Budget-aware scoring = future work.
"""
import math

FEATURES = ["vibe_any_match", "vibe_overlap", "landmark_tier", "visit_duration_min", "price_rel"]


def split_vibes(text):
    """'Cultural, Scenic' -> {'Cultural', 'Scenic'}"""
    return {v.strip() for v in str(text).split(",") if v.strip()}


def to_number(value, default=math.nan):
    try:
        f = float(str(value).strip())
        return default if math.isnan(f) else f
    except ValueError:
        return default


def place_cost(place, request):
    """Cost of one place for the whole group, in USD.

    Shared cost rule: local price x locals + foreigner price x foreigners (min prices).
    """
    local = to_number(place.get("price_local_min"), 0.0)
    foreign = to_number(place.get("price_foreigner_min"), 0.0)
    return local * request["travelers_local"] + foreign * request["travelers_foreign"]


def province_medians(places):
    """{(province, category): median price_foreigner_min} over the given places (a DataFrame)."""
    prices = places.assign(_p=places["price_foreigner_min"].map(to_number))
    return prices.groupby(["province", "category"])["_p"].median().to_dict()


def make_features(place, request, medians):
    """Return {feature name: number} for one place and one request."""
    wanted = request["vibes"]
    has = split_vibes(place.get("vibes", ""))
    overlap = len(wanted & has) / len(wanted) if wanted else 0.0

    median = medians.get((place.get("province"), place.get("category")), math.nan)
    price = to_number(place.get("price_foreigner_min"))
    if math.isnan(price) or math.isnan(median):
        price_rel = math.nan
    elif median > 0:
        price_rel = price / median
    else:
        price_rel = 1.0 if price == 0 else 2.0  # everything else is free

    return {
        "vibe_any_match": 1 if overlap > 0 else 0,
        "vibe_overlap": round(overlap, 4),
        "landmark_tier": to_number(place.get("landmark_tier")),
        "visit_duration_min": to_number(place.get("visit_duration_min")),
        "price_rel": round(price_rel, 4) if not math.isnan(price_rel) else math.nan,
    }
