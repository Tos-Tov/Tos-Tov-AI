import math

import pandas as pd

from ml import baseline
from ml.evaluate import evaluate_trips, match_at_n, ndcg_at_k, recall_at_k
from ml.train import choose_model


def test_perfect_ranking_scores_one():
    scores, labels = [0.9, 0.8, 0.1, 0.0], [1, 1, 0, 0]
    assert recall_at_k(scores, labels, 2) == 1
    assert ndcg_at_k(scores, labels, 2) == 1
    assert match_at_n(scores, labels) == 1


def test_worst_ranking():
    scores, labels = [0.9, 0.8, 0.1, 0.0], [0, 0, 1, 1]
    assert recall_at_k(scores, labels, 2) == 0 and match_at_n(scores, labels) == 0


def test_ndcg_rewards_higher_positions():
    labels = [1, 0, 0, 0]
    assert ndcg_at_k([0.9, 0.5, 0.4, 0.3], labels, 3) > ndcg_at_k([0.3, 0.9, 0.5, 0.4], labels, 3)


def test_no_picks_gives_nan():
    assert math.isnan(recall_at_k([0.1, 0.2], [0, 0]))


def test_evaluate_trips_one_row_per_trip():
    table = pd.DataFrame({"trip_id": ["1", "1", "2", "2"], "picked": [1, 0, 0, 1]})
    result = evaluate_trips(table, [0.9, 0.1, 0.9, 0.1], k=1)
    assert list(result["recall@1"]) == [1.0, 0.0]


def test_baseline_prefers_vibe_match():
    table = pd.DataFrame({"vibe_overlap": [1.0, 0.0], "vibe_any_match": [1, 0],
                          "landmark_tier": [1, 3]})
    s = baseline.score(table)
    assert s[0] > s[1]


def test_simplest_model_wins_when_close():
    summary = pd.DataFrame({"ndcg@10_mean": [0.60, 0.61], "ndcg@10_se": [0.02, 0.02]},
                           index=["logistic_regression", "random_forest"])
    assert choose_model(summary) == ("logistic_regression", "random_forest")
