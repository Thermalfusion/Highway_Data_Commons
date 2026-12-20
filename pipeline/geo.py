"""Distance helpers. Flat-earth approximation, within about 1% across Georgia."""

import functools
from pathlib import Path

import numpy as np
import shapefile
import shapely
from shapely import affinity
from shapely.geometry import shape

COUNTIES = Path(__file__).resolve().parent.parent / "data/raw/cb_2023_us_county_500k.zip"
METERS_PER_DEGREE = 111_000
X_SCALE = np.cos(np.radians(32.7))  # middle of Georgia


def meters_between(lat1, lon1, lat2, lon2) -> np.ndarray:
    dy = np.asarray(lat1) - np.asarray(lat2)
    dx = (np.asarray(lon1) - np.asarray(lon2)) * X_SCALE
    return np.hypot(dx, dy) * METERS_PER_DEGREE


@functools.cache
def counties(state_fips: str) -> dict:
    """County FIPS code -> boundary, with x scaled to match latitude."""
    out = {}
    for r in shapefile.Reader(str(COUNTIES)).iterShapeRecords():
        if r.record["STATEFP"] == state_fips:
            poly = affinity.scale(shape(r.shape.__geo_interface__), xfact=X_SCALE, origin=(0, 0))
            out[r.record["COUNTYFP"]] = poly
    return out


def meters_outside_county(lat, lon, county_codes, state_codes=None) -> np.ndarray:
    """Distance from each point to its coded county: 0 if inside, NaN if there is no such county.

    Assumes Georgia unless state_codes is given.
    """
    points = shapely.points(np.asarray(lon) * X_SCALE, np.asarray(lat))
    if state_codes is None:
        state_codes = ["13"] * len(points)
    out = []
    for state, county, point in zip(state_codes, county_codes, points):
        poly = counties(state).get(county) if state else None
        out.append(poly.distance(point) if poly is not None else np.nan)
    return np.array(out) * METERS_PER_DEGREE
