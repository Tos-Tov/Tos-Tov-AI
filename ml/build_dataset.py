"""Turn reference trips into the training table.

For every reference trip, list every candidate place in that province
(attractions and dining; hotels are not scored by the model), remove places that
cost more than the trip's remaining daily budget (same rule as the app), and make one row:

    trip_id | place_id | features... | picked (1 = in the human's trip, 0 = not)

60 trips x ~40 candidates = ~2,400 rows.

Reads:    validated reference trips + data/clean/places_clean.csv
Produces: data/training/training_table_<date>.csv  (upload the snapshot to Drive)
Uses:     features.make_features
When:     after validate_trips.py passes
"""


def build(trips, trip_places, places):
    """Return the training table as a pandas DataFrame."""
    raise NotImplementedError("TODO")
