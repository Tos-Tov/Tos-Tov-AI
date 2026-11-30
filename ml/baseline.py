"""Rule-based scorer: no machine learning, just a hand-written formula.

Two jobs:
  1. Make the whole pipeline work end to end before any model exists.
  2. Be the score to beat: the trained model must do better than this.

Example formula (to tune):
    score = 2 * vibe_overlap + landmark_tier - (1 if cost_vs_budget > 1 else 0)
"""


def score(features):
    """Return a score for one row of features (higher = better fit)."""
    raise NotImplementedError("TODO: build before train.py")
