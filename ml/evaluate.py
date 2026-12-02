"""Measure how well a scorer ranks the places the human picked.

For each trip, the scorer gives every candidate place a score. We sort the places by score
(best first) and check where the human's picks ended up:

  - recall_at_k: of the places the human picked, how many are in the top K?
                 (6 of 8 picks in the top 10 -> 0.75)
  - ndcg_at_k:   like recall, but a pick at position 1 counts more than a pick at position 10.
                 1.0 = all picks at the very top.
  - match_at_n:  give the scorer as many slots as the human used (n = number of picks).
                 How many of them match? This is the easiest one to explain.

Trip-level checks (budget compliance, stops per day, route gain) need the pick and route
steps, so they come later.
"""
import math

import numpy as np
import pandas as pd

K = 10


def _ranked_labels(scores, labels):
    """Labels sorted by score, best first. Ties are broken by original order (stable)."""
    order = np.argsort(-np.asarray(scores, dtype=float), kind="stable")
    return np.asarray(labels)[order]


def recall_at_k(scores, labels, k=K):
    labels = np.asarray(labels)
    total = labels.sum()
    if total == 0:
        return math.nan
    return _ranked_labels(scores, labels)[:k].sum() / total


def ndcg_at_k(scores, labels, k=K):
    labels = np.asarray(labels)
    if labels.sum() == 0:
        return math.nan
    gains = _ranked_labels(scores, labels)[:k]
    discounts = 1 / np.log2(np.arange(2, len(gains) + 2))
    dcg = (gains * discounts).sum()
    ideal = np.sort(labels)[::-1][:k]
    idcg = (ideal * discounts[:len(ideal)]).sum()
    return dcg / idcg


def match_at_n(scores, labels):
    labels = np.asarray(labels)
    n = int(labels.sum())
    if n == 0:
        return math.nan
    return _ranked_labels(scores, labels)[:n].sum() / n


def evaluate_trips(table, scores, k=K):
    """One row per trip with the three scores. `scores` lines up with `table` rows."""
    df = table[["trip_id", "picked"]].copy()
    df["_score"] = np.asarray(scores, dtype=float)
    rows = []
    for tid, g in df.groupby("trip_id", sort=False):
        s, y = g["_score"].values, g["picked"].values
        rows.append({"trip_id": tid, f"recall@{k}": recall_at_k(s, y, k),
                     f"ndcg@{k}": ndcg_at_k(s, y, k), "match@n": match_at_n(s, y)})
    return pd.DataFrame(rows)
