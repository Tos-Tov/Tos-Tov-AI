"""Measure how good a scorer is on trips it has not seen.

Model level (per trip):
  - Recall@K: of the places the human picked, how many are in the top K
  - NDCG@K:   same, but rewards putting the right places near the top

Trip level:
  - overlap with the reference trip
  - budget compliance
  - places per day
  - route gain (travel time of optimized order vs reference / random order)

Compares: baseline vs logistic regression vs random forest vs human agreement.
"""


def recall_at_k(ranked_place_ids, picked_place_ids, k):
    raise NotImplementedError("TODO")


def ndcg_at_k(ranked_place_ids, picked_place_ids, k):
    raise NotImplementedError("TODO")
