"""Shared feature function: place + user request -> numbers the model can read.

IMPORTANT: training (build_dataset.py) AND the live service (service/app.py) both use
this file. If it changes, retrain the model. Change it only through a pull request.

Features (agreed 9 Nov, budget removed 30 Nov):
  - vibe_any_match     1 if the place has any requested vibe, else 0
  - vibe_overlap       share of requested vibes the place has (0-1)
  - landmark_tier      1-3 (3 = national icon, 2 = province highlight, 1 = minor)
  - visit_duration_min
  - price_rel          (optional) price compared with the same category in the province
                       (median computed inside each training fold)

Budget is NOT a model feature. It is a rule: places costing more than the remaining
daily budget are removed from the candidates before scoring, in training
(build_dataset.py) and in the app (service/app.py) alike.
Budget-aware scoring = future work.
"""


def make_features(place, request, province_medians):
    """Return a dict of feature name -> number for one place and one request."""
    raise NotImplementedError("TODO")
