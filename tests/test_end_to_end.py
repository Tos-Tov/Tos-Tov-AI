import pandas as pd
from conftest import good_place

from pipeline.core import clean_places
from pipeline.export import write_clean
from pipeline.report import write_reports


def test_files_are_written(rules, make_df, tmp_path):
    raw = make_df(good_place(), good_place(**{" ": "2", "name_en": "Broken", "name_kh": "",
                                              "latitude": "13.2", "collected_by": "Mana"}))
    result = clean_places(raw, rules)
    write_clean(result.clean, rules, tmp_path / "clean")
    write_reports(result, rules, tmp_path / "reports", "test.csv")

    clean = pd.read_csv(tmp_path / "clean" / "places_clean.csv", dtype=str, encoding="utf-8-sig")
    vibes = pd.read_csv(tmp_path / "clean" / "place_vibes.csv", encoding="utf-8-sig")
    assert list(clean["place_id"]) == ["1"]
    assert list(clean.columns) == rules["export_columns"]
    assert set(vibes["vibe_id"]) == {5, 8}  # Cultural, Scenic
    assert (tmp_path / "reports" / "issues_by_collector" / "Mana.csv").exists()
    assert "AI readiness" in (tmp_path / "reports" / "summary.md").read_text(encoding="utf-8")
