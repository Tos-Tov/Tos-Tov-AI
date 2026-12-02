"""Rule-based scorer: no machine learning, just a hand-written formula.

Two jobs:
  1. Make the whole pipeline work end to end before any model exists.
  2. Be the score to beat: a trained model must do better than this, or it adds nothing.

Formula: vibe match counts most, fame (landmark tier) breaks ties.
    score = 2 * vibe_overlap + vibe_any_match + landmark_tier / 3
"""
import numpy as np


def score(table):
    """Score every row of a training table (higher = better fit)."""
    overlap = table["vibe_overlap"].fillna(0).to_numpy(dtype=float)
    any_match = table["vibe_any_match"].fillna(0).to_numpy(dtype=float)
    tier = table["landmark_tier"].fillna(1).to_numpy(dtype=float)
    return 2 * overlap + any_match + tier / 3


if __name__ == "__main__":
    import pandas as pd
    import sys
    from ml.evaluate import evaluate_trips

    table = pd.read_csv(sys.argv[1])
    print(evaluate_trips(table, score(table)).drop(columns="trip_id").mean().round(3))
