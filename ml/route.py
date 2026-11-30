"""Route optimization: put one day's places in the shortest order.

Algorithm (no learning):
  1. Nearest-neighbour: start at the hotel, always go to the closest unvisited place,
     return to the hotel.
  2. 2-opt: try reversing parts of the route; keep any change that makes it shorter;
     stop when nothing helps.

Time-limit loop: if the day (visits + travel) runs over DAILY_LIMIT_MIN, drop the
lowest-scored place and route again.

Travel times: OpenRouteService matrix (cached), straight-line distance as fallback.
"""

DAILY_LIMIT_MIN = 8 * 60  # default, pending team decision


def nearest_neighbour(hotel, places, travel_time):
    raise NotImplementedError("TODO")


def two_opt(route, travel_time):
    raise NotImplementedError("TODO")
