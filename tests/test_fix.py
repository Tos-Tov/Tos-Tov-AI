from conftest import good_place

from pipeline.fix import fix_number, fix_sources, fix_vibes, run_fixes


def test_blank_id_header_becomes_place_id(rules, make_df):
    df, _, _, _ = run_fixes(make_df(good_place()), rules, None)
    assert "place_id" in df.columns and "name_km" in df.columns and "vibes" in df.columns


def test_spaces_and_spelling_are_fixed_and_logged(rules, make_df):
    raw = make_df(good_place(name_en="  Phnom   Sampeau ", category="attraction",
                             province="battambang", status="accepted", collected_by="Panha "))
    df, log, _, _ = run_fixes(raw, rules, None)
    row = df.iloc[0]
    assert (row["name_en"], row["category"], row["province"], row["status"], row["collected_by"]) == \
           ("Phnom Sampeau", "Attraction", "Battambang", "Accepted", "Panha")
    assert len(log.to_frame()) >= 4


def test_numbers_are_cleaned():
    assert fix_number("103.8741°") == "103.8741"
    assert fix_number("$5") == "5"
    assert fix_number("5.0") == "5"
    assert fix_number("13,05") == "13.05"
    assert fix_number("") == ""
    assert fix_number("abc") == "abc"


def test_vibes_are_mapped_and_deduplicated(rules):
    assert fix_vibes("Historical, cultural; Relaxing", rules["vibes"], rules["vibe_map"]) == \
           "Cultural, Peaceful"


def test_unknown_vibe_is_kept_for_the_checks(rules):
    assert fix_vibes("Spooky", rules["vibes"], rules["vibe_map"]) == "Spooky"


def test_sources_use_one_separator():
    assert fix_sources(" Google Maps , Tripadvisor;Trip.com") == "Google Maps; Tripadvisor; Trip.com"


def test_empty_rows_are_dropped(rules, make_df):
    blank = {k: "" for k in good_place()}
    _, _, dropped, _ = run_fixes(make_df(good_place(), blank), rules, None)
    assert dropped == 1


def test_override_is_applied_and_logged(rules, make_df):
    import pandas as pd
    overrides = pd.DataFrame([{"place_id": "1", "column": "description_en", "new_value": "Fixed.",
                               "reason": "wrong column", "added_by": "Cupid"}])
    df, log, _, _ = run_fixes(make_df(good_place(description_en="2.5")), rules, overrides)
    assert df.iloc[0]["description_en"] == "Fixed."
    assert "override" in log.to_frame().iloc[0]["rule"]
