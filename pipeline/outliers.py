"""Unusual prices and locations, using the IQR rule. These are warnings, not errors."""
import pandas as pd

from .checks import checked_rows, to_float
from .duplicates import distance_m


def _upper_fence(values, k):
    q1, q3 = values.quantile(0.25), values.quantile(0.75)
    iqr = q3 - q1
    return None if iqr <= 0 else q3 + k * iqr


def run_outlier_checks(df, rules, issues):
    cfg = rules["checks"]
    k, min_n = cfg["iqr_k"], cfg["min_group_size"]
    rows = checked_rows(df).copy()

    # Prices: compare with the same category in the same province.
    if {"price_foreigner_max", "category", "province"} <= set(rows.columns):
        rows["_price"] = rows["price_foreigner_max"].map(to_float)
        for _, g in rows.dropna(subset=["_price"]).groupby(["province", "category"]):
            if len(g) < min_n:
                continue
            fence = _upper_fence(g["_price"], k)
            if fence is None:
                continue
            for _, r in g[g["_price"] > fence].iterrows():
                issues.add(r, "price_outlier", "price_foreigner_max", r["price_foreigner_max"],
                           f"Much higher than other {r['category']} places in {r['province']} "
                           f"(usual max about {fence:.0f}). Check it, or add to config/ignore.csv")

    # Locations: distance from the middle of the province's places.
    if {"latitude", "longitude", "province"} <= set(rows.columns):
        rows["_lat"] = rows["latitude"].map(to_float)
        rows["_lon"] = rows["longitude"].map(to_float)
        for prov, g in rows.dropna(subset=["_lat", "_lon"]).groupby("province"):
            if len(g) < min_n:
                continue
            c_lat, c_lon = g["_lat"].median(), g["_lon"].median()
            dist = g.apply(lambda r: distance_m(r["_lat"], r["_lon"], c_lat, c_lon) / 1000, axis=1)
            fence = _upper_fence(pd.Series(dist), k)
            if fence is None:
                continue
            for i in dist[dist > fence].index:
                r = g.loc[i]
                issues.add(r, "location_outlier", "latitude/longitude", f"{dist[i]:.0f} km from centre",
                           f"Far from the other places in {prov}. Check the coordinates, "
                           "or add to config/ignore.csv if it is a real day trip")
