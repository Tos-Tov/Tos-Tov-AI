import pandas as pd
from conftest import good_place

from pipeline.core import apply_ignore, clean_places
from pipeline.duplicates import distance_m


def test_distance():
    assert round(distance_m(13.0, 103.0, 13.0, 103.0)) == 0
    assert 1100 < distance_m(13.0, 103.0, 13.01, 103.0) < 1120


def test_same_name_is_a_duplicate(rules, make_df):
    a = good_place()
    b = good_place(**{" ": "2"})
    result = clean_places(make_df(a, b), rules)
    dup = result.issues[result.issues["rule"] == "duplicate_name"]
    assert set(dup["place_id"]) == {"1", "2"} and len(result.clean) == 0


def test_same_spot_different_name_is_a_warning(rules, make_df):
    a = good_place()
    b = good_place(**{" ": "2", "name_en": "Prasat Sampeau", "name_kh": "ប្រាសាទ"})
    result = clean_places(make_df(a, b), rules)
    dup = result.issues[result.issues["rule"] == "duplicate_location"]
    assert len(dup) == 2 and set(dup["severity"]) == {"warning"}


def test_hotel_and_restaurant_at_same_spot_are_fine(rules, make_df):
    a = good_place(category="Restaurant or cafe")
    b = good_place(**{" ": "2", "name_en": "Hotel X", "name_kh": "សណ្ឋាគារ", "category": "Hotel",
                      "price_unit": "Per room"})
    result = clean_places(make_df(a, b), rules)
    assert "duplicate_location" not in set(result.issues["rule"])


def test_price_outlier(rules, make_df):
    rows = [good_place(**{" ": str(i), "name_en": f"Place {i}", "name_kh": f"ក{i}",
                          "latitude": str(13.0 + i * 0.01), "price_foreigner_min": str(p),
                          "price_foreigner_max": str(p)})
            for i, p in enumerate([1, 2, 2, 3, 3, 4, 50], start=1)]
    result = clean_places(make_df(*rows), rules)
    out = result.issues[result.issues["rule"] == "price_outlier"]
    assert list(out["place_id"]) == ["7"]


def test_ignore_drops_warnings_but_never_errors():
    issues = pd.DataFrame([
        {"place_id": "1", "rule": "price_outlier", "severity": "warning"},
        {"place_id": "2", "rule": "missing_value", "severity": "error"},
    ])
    ignore = pd.DataFrame([{"place_id": "1", "rule": "price_outlier"},
                           {"place_id": "2", "rule": "missing_value"}])
    kept, ignored, notes = apply_ignore(issues, ignore)
    assert ignored == 1 and list(kept["place_id"]) == ["2"] and notes
