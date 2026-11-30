"""Find the same place entered twice. Every copy is flagged; reject all but one in the sheet."""
import math
import re

from .checks import checked_rows, to_float


def _norm(name):
    return re.sub(r"[^\w]+", " ", str(name).lower(), flags=re.UNICODE).strip()


def distance_m(lat1, lon1, lat2, lon2):
    """Distance in metres between two points (haversine)."""
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _flag_groups(df, key_cols, column, issues):
    rows = checked_rows(df)
    keys = rows[key_cols].apply(lambda r: tuple(_norm(v) for v in r), axis=1)
    keys = keys[keys.apply(lambda k: all(k))]  # ignore blank names
    for key, idx in keys.groupby(keys).groups.items():
        if len(idx) < 2:
            continue
        ids = ", ".join(rows.loc[i, "place_id"] for i in idx)
        for i in idx:
            issues.add(rows.loc[i], "duplicate_name", column, rows.loc[i, column],
                       f"Same {column} as places {ids}. Keep one; set the others to Rejected")


def run_duplicate_checks(df, rules, issues):
    cols = set(df.columns)
    if {"name_en", "province"} <= cols:
        _flag_groups(df, ["name_en", "province"], "name_en", issues)
    if {"name_km", "province", "category"} <= cols:
        _flag_groups(df, ["name_km", "province", "category"], "name_km", issues)

    if not {"latitude", "longitude", "category", "name_en"} <= cols:
        return
    limit = rules["checks"]["duplicate_distance_m"]
    rows = checked_rows(df)
    pts = [(i, to_float(r["latitude"]), to_float(r["longitude"])) for i, r in rows.iterrows()]
    pts = [p for p in pts if p[1] is not None and p[2] is not None]
    for a in range(len(pts)):
        for b in range(a + 1, len(pts)):
            i, j = pts[a][0], pts[b][0]
            ri, rj = rows.loc[i], rows.loc[j]
            if ri["category"] != rj["category"] or _norm(ri["name_en"]) == _norm(rj["name_en"]):
                continue  # same name is already reported above
            d = distance_m(pts[a][1], pts[a][2], pts[b][1], pts[b][2])
            if d <= limit:
                for me, other in ((ri, rj), (rj, ri)):
                    issues.add(me, "duplicate_location", "latitude/longitude",
                               f"{round(d)} m from place {other['place_id']}",
                               f"Same spot as '{other['name_en']}' ({other['place_id']}). "
                               "If it is the same place, keep one; otherwise fix the coordinates")
