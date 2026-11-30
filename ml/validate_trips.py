"""Safety check for reference trips, run before any training.

Reads:    reference_trips.csv, reference_trip_places.csv, data/clean/places_clean.csv
Produces: a list of problems to fix in the Google Sheet (nothing is changed here)
When:     right after the team finishes reviewing the reference trips

Checks:
  - every place_id exists in places_clean.csv (accepted, error-free places only)
  - every place is in the same province as its trip
  - role is one of: attraction, lunch, dinner, hotel
  - no day has more than MAX_STOPS stops
  - day and order numbers have no gaps or repeats
  - every vibe of the trip is one of the 10 vibes
  - every place fits the trip's budget (budget is a strict rule, so a trip must
    follow its own budget, or training contradicts itself)
"""

MAX_STOPS_PER_DAY = 10
ROLES = {"attraction", "lunch", "dinner", "hotel"}
VIBES = {
    "Nature", "Peaceful", "Lively", "Adventurous", "Cultural",
    "Cozy", "Romantic", "Scenic", "Beach", "Foodie",
}


def validate(trips, trip_places, places):
    """Return a list of problems: (trip_id, rule, detail)."""
    raise NotImplementedError("TODO: build after the reference-trip review")


if __name__ == "__main__":
    raise SystemExit("TODO: not built yet")
