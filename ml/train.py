"""Train and compare the two models (decided 9 Nov):
  - logistic regression (expected winner: simplest, explainable)
  - random forest

Cross-validation: repeated 5-fold at TRIP level (5 x 5 = 25 rounds), stratified by
province. All rows of one trip stay in the same fold.
Pick the simplest model within one standard error of the best, refit on all trips,
save to ml/models/ with joblib and write the version note.

Reads:    training table CSV
Produces: scores per model per round + ml/models/place_scorer_v<N>.joblib
"""

N_SPLITS = 5
N_REPEATS = 5
RANDOM_STATE = 42


def main():
    raise NotImplementedError("TODO: Capstone I weeks 6-9")


if __name__ == "__main__":
    main()
