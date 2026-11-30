import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.load import load_config  # noqa: E402


@pytest.fixture
def rules():
    return load_config(ROOT)[0]


def good_place(**changes):
    """One valid, accepted place. Pass column=value to change it."""
    row = {
        " ": "1", "name_en": "Phnom Sampeau", "name_kh": "ភ្នំសំពៅ", "category": "Attraction",
        "province": "Battambang", "latitude": "13.0205", "longitude": "103.097",
        "description_en": "A limestone mountain.", "description_kh": "ភ្នំថ្មកំបោរ",
        "price_local _min": "0", "price_local_max": "0", "price_foreigner_min": "2",
        "price_foreigner_max": "2", "price_unit": "Per person",
        "sources": "Google Maps; Tourism Cambodia", "verified": "Yes", "collected_by": "Panha",
        "status": "Accepted", "vibe": "Cultural, Scenic", "landmark_tier": "3",
    }
    row.update(changes)
    return row


@pytest.fixture
def make_df():
    def _make(*rows):
        return pd.DataFrame(list(rows), dtype=str)
    return _make
