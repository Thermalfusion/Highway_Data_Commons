"""Link each fatal crash to the nearest bridge point within 100 meters.

Bridge points are Items 16 and 17. Bridges that failed the county test in load_nbi are skipped.
Writes linkage.json, linked_crashes_100m.csv and map_data.js. Run load_nbi and load_fars first.
"""

import json

import numpy as np
import pandas as pd
import shapely
from shapely import affinity

from pipeline.geo import X_SCALE, counties
from pipeline.load_fars import GEORGIA, OUT, has_location, read_table

RULE_METERS = 100
DISTANCES = (50, 100, 150, 250)
EARTH_RADIUS = 6_371_009


def distances(lat, lon, lats, lons) -> np.ndarray:
    """Great-circle distance in meters from one point to many."""
    a, b, c, d = map(np.radians, (lat, lon, lats, lons))
    h = np.sin((c - a) / 2) ** 2 + np.cos(a) * np.cos(c) * np.sin((d - b) / 2) ** 2
    return 2 * EARTH_RADIUS * np.arcsin(np.sqrt(h))


def nearest(crashes: pd.DataFrame, lats: np.ndarray, lons: np.ndarray) -> pd.DataFrame:
    rows = []
    for lat, lon in zip(crashes["lat"], crashes["lon"]):
        d = distances(lat, lon, lats, lons)
        rows.append((int(d.argmin()), float(d.min()), int((d <= RULE_METERS).sum())))
    return pd.DataFrame(rows, columns=["bridge", "meters", "bridges_in_range"], index=crashes.index)


def squeeze(s: pd.Series) -> np.ndarray:
    """Collapse the padding in fixed-width source text."""
    return s.str.split().str.join(" ").to_numpy()


def pack(lat, lon) -> list[list[int]]:
    """Degrees x 100,000 as integers (about 1 meter), to keep the map file small."""
    return [[round(a * 1e5), round(o * 1e5)] for a, o in zip(lat, lon)]


def main() -> None:
    all_crashes = pd.read_csv(OUT / "fars_ga_2023_crashes.csv", dtype=str, keep_default_na=False)
    crashes = all_crashes[has_location(all_crashes)].reset_index(drop=True)
    crashes["lat"], crashes["lon"] = crashes["LATITUDE"].astype(float), crashes["LONGITUD"].astype(float)
    crashes["area"] = crashes["RUR_URB"].map({"1": "Rural", "2": "Urban"})

    bridges = pd.read_csv(OUT / "nbi_ga_2025_bridges.csv", dtype=str, keep_default_na=False)
    loc = pd.read_csv(OUT / "nbi_ga_2025_locations.csv", dtype={"STRUCTURE_NUMBER_008": str})
    assert (bridges["STRUCTURE_NUMBER_008"].str.strip() == loc["STRUCTURE_NUMBER_008"].str.strip()).all()
    keep = loc["use_for_linkage"]
    bridges, loc = bridges[keep].reset_index(drop=True), loc[keep].reset_index(drop=True)

    near = nearest(crashes, loc["lat"].to_numpy(), loc["lon"].to_numpy())
    # sensitivity check: same rule, decimal columns
    other = nearest(
        crashes, bridges["LATDD"].astype(float).to_numpy(), bridges["LONGDD"].astype(float).to_numpy()
    )
    # known bridge strikes, used to test the rule
    events = read_table("vevent")
    struck = crashes["ST_CASE"].isin(events.loc[events["SOENAME"].str.startswith("Bridge "), "ST_CASE"])

    linked = near["meters"] <= RULE_METERS
    m = pd.concat([crashes, near], axis=1)[linked].sort_values("meters")
    b = bridges.iloc[m["bridge"]]
    table = pd.DataFrame(
        {
            "crash_id": m["ST_CASE"].to_numpy(),
            "county": m["COUNTYNAME"]
            .str.replace(r"\s*\(\d+\)$", "", regex=True)
            .str.title()
            .replace({"Dekalb": "DeKalb", "Mcduffie": "McDuffie", "Mcintosh": "McIntosh"})
            .to_numpy(),
            "area": m["area"].to_numpy(),
            "crash_road": squeeze(m["TWAY_ID"]),
            "bridge_id": squeeze(b["STRUCTURE_NUMBER_008"]),
            "bridge_carries": squeeze(b["FACILITY_CARRIED_007"].str.strip("'")),
            "bridge_crosses": squeeze(b["FEATURES_DESC_006A"].str.strip("'")),
            "is_culvert": (b["STRUCTURE_TYPE_043B"] == "19").to_numpy(),
            "meters": m["meters"].round(0).astype(int).to_numpy(),
            "bridges_within_100_m": m["bridges_in_range"].to_numpy(),
            "crash_lat": m["lat"].round(6).to_numpy(),
            "crash_lon": m["lon"].round(6).to_numpy(),
            "bridge_lat": loc["lat"].iloc[m["bridge"]].to_numpy(),
            "bridge_lon": loc["lon"].iloc[m["bridge"]].to_numpy(),
        }
    )
    table.to_csv(OUT / "linked_crashes_100m.csv", index=False)

    by_area = crashes["area"].value_counts()
    out = {
        "rule_meters": RULE_METERS,
        "crashes": len(all_crashes),
        "crashes_mapped": len(crashes),
        "bridges_used": len(bridges),
        "bridges_left_out": int((~keep).sum()),
        "linked": int(linked.sum()),
        "linked_pct": round(100 * linked.mean(), 1),
        "distinct_nearest_bridges": int(table["bridge_id"].nunique()),
        "linked_to_culverts": int(table["is_culvert"].sum()),
        "linked_with_more_than_one_bridge_in_range": int((table["bridges_within_100_m"] > 1).sum()),
        "other_coordinates": {
            "linked": int((other["meters"] <= RULE_METERS).sum()),
            "linked_either_way": int((linked & (other["meters"] <= RULE_METERS)).sum()),
        },
        "struck_bridge": int(struck.sum()),
        "by_area": {
            a: {
                "linked": int((linked & (crashes["area"] == a)).sum()),
                "of": int(by_area[a]),
                "pct": round(100 * linked[crashes["area"] == a].mean(), 1),
            }
            for a in ("Rural", "Urban")
        },
        "by_distance": [
            {
                "meters": d,
                "linked": int((near["meters"] <= d).sum()),
                "pct": round(100 * (near["meters"] <= d).mean(), 1),
                "struck_found": int((struck & (near["meters"] <= d)).sum()),
            }
            for d in DISTANCES
        ],
    }
    (OUT / "linkage.json").write_text(json.dumps(out, indent=1) + "\n")

    state = shapely.union_all(list(counties(GEORGIA).values())).simplify(0.004)
    state = affinity.scale(state, xfact=1 / X_SCALE, origin=(0, 0))
    parts = [p for p in getattr(state, "geoms", [state]) if p.area > 0.001]
    data = {
        "outline": [pack(*reversed(p.exterior.xy)) for p in parts],
        "bridges": pack(loc["lat"], loc["lon"]),
        "unlinked": pack(crashes["lat"][~linked], crashes["lon"][~linked]),
    }
    (OUT / "map_data.js").write_text("const MAP_DATA=" + json.dumps(data, separators=(",", ":")) + ";\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
