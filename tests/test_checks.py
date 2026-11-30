from conftest import good_place

from pipeline.core import clean_places


def rules_hit(rules, make_df, *rows):
    result = clean_places(make_df(*rows), rules)
    return set(result.issues["rule"]), result


def test_good_place_is_exported(rules, make_df):
    hit, result = rules_hit(rules, make_df, good_place())
    assert not {"missing_value", "outside_province"} & hit
    assert len(result.clean) == 1


def test_missing_value_blocks_export(rules, make_df):
    hit, result = rules_hit(rules, make_df, good_place(name_kh=""))
    assert "missing_value" in hit and len(result.clean) == 0


def test_draft_is_checked_but_not_exported(rules, make_df):
    _, result = rules_hit(rules, make_df, good_place(status="Draft"))
    assert len(result.clean) == 0


def test_rejected_rows_are_not_checked(rules, make_df):
    hit, _ = rules_hit(rules, make_df, good_place(status="Rejected", name_kh=""))
    assert "missing_value" not in hit


def test_number_in_text_column(rules, make_df):
    hit, _ = rules_hit(rules, make_df, good_place(description_en="2.5"))
    assert "text_looks_numeric" in hit


def test_coordinates_outside_province(rules, make_df):
    hit, _ = rules_hit(rules, make_df, good_place(latitude="10.3", longitude="103.133"))
    assert "outside_province" in hit


def test_bad_coordinate(rules, make_df):
    hit, _ = rules_hit(rules, make_df, good_place(latitude="13.02N"))
    assert "bad_coordinate" in hit


def test_price_min_above_max(rules, make_df):
    hit, _ = rules_hit(rules, make_df, good_place(price_foreigner_min="10", price_foreigner_max="5"))
    assert "price_min_above_max" in hit


def test_wide_price_range_is_a_warning(rules, make_df):
    _, result = rules_hit(rules, make_df, good_place(price_foreigner_min="5", price_foreigner_max="40"))
    row = result.issues[result.issues["rule"] == "wide_price_range"].iloc[0]
    assert row["severity"] == "warning" and len(result.clean) == 1


def test_invalid_category_vibe_and_tier(rules, make_df):
    hit, _ = rules_hit(rules, make_df, good_place(category="Museum", vibe="Spooky", landmark_tier="5"))
    assert {"invalid_category", "invalid_vibe", "invalid_landmark_tier"} <= hit


def test_weak_sources_when_verified(rules, make_df):
    hit, _ = rules_hit(rules, make_df, good_place(sources="Google Maps"))
    assert "weak_sources" in hit
    hit, _ = rules_hit(rules, make_df, good_place(sources="Google Maps", verified="No"))
    assert "weak_sources" not in hit


def test_hotel_priced_per_person_is_flagged(rules, make_df):
    hit, _ = rules_hit(rules, make_df, good_place(category="Hotel"))
    assert "unit_category_mismatch" in hit


def test_duplicate_ids(rules, make_df):
    hit, _ = rules_hit(rules, make_df, good_place(), good_place(name_en="Other", name_kh="ផ្សេង",
                                                               latitude="13.1", longitude="103.2"))
    assert "duplicate_id" in hit
