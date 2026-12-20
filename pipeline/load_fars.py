"""Extract Georgia from the FARS 2023 Final File and check it.

Writes fars_ga_2023_crashes.csv, fars_codes.json (codes with their official labels) and
fars_checks.json. Vehicle and person records stay in the zip.
"""

import json
import re
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
ZIP = ROOT / "data/raw/FARS2023NationalCSV.zip"
OUT = ROOT / "data/processed"
GEORGIA = "13"
LEVELS = ("accident", "vehicle", "person")

# Rough bounding box, enough to catch placeholder coordinates
GA_LAT = (30.2, 35.1)
GA_LON = (-85.7, -80.7)

# Labels meaning "the value is not known". "Not Applicable" and "None" are real answers,
# and partial unknowns such as "Dark - Unknown Lighting" still carry information.
NOT_KNOWN = re.compile(r"^(M99-)?(unknown|not reported|reported as unknown|not available)\b", re.IGNORECASE)


def read_table(name: str) -> pd.DataFrame:
    """Georgia rows of one FARS table, all columns as text."""
    with zipfile.ZipFile(ZIP) as z, z.open(f"FARS2023NationalCSV/{name}.csv") as f:
        df = pd.read_csv(f, dtype=str, keep_default_na=False, encoding="utf-8-sig", encoding_errors="replace")
    return df[df["STATE"] == GEORGIA].reset_index(drop=True)


def code_table(df: pd.DataFrame) -> dict:
    """Code -> label for every column that has a <column>NAME twin."""
    out = {}
    for col in df.columns:
        label = col + "NAME"
        if label not in df.columns:
            continue
        pairs = df[[col, label]].drop_duplicates()
        if len(pairs) > 120 or (pairs[col] == pairs[label]).all():
            continue
        out[col] = {
            c: {"label": n, "not_known": bool(NOT_KNOWN.match(n.strip()))}
            for c, n in sorted(pairs.itertuples(index=False, name=None))
        }
    return out


def has_location(df: pd.DataFrame) -> pd.Series:
    lat = pd.to_numeric(df["LATITUDE"], errors="coerce")
    lon = pd.to_numeric(df["LONGITUD"], errors="coerce")
    return lat.between(*GA_LAT) & lon.between(*GA_LON)


def main() -> None:
    tables = {name: read_table(name) for name in LEVELS}
    crashes = tables["accident"]
    located = has_location(crashes)
    killed_persons = int((tables["person"]["INJ_SEV"] == "4").sum())
    fatals = int(crashes["FATALS"].astype(int).sum())
    checks = {
        "source": ZIP.name,
        "crashes": len(crashes),
        "vehicles": len(tables["vehicle"]),
        "persons": len(tables["person"]),
        "fatalities_from_crash_file": fatals,
        "fatalities_from_person_file": killed_persons,
        "fatalities_agree": fatals == killed_persons,
        "duplicate_crash_ids": int(crashes["ST_CASE"].duplicated().sum()),
        "all_vehicles_match_a_crash": bool(tables["vehicle"]["ST_CASE"].isin(crashes["ST_CASE"]).all()),
        "all_persons_match_a_crash": bool(tables["person"]["ST_CASE"].isin(crashes["ST_CASE"]).all()),
        "crashes_with_usable_location": int(located.sum()),
        "crashes_without_usable_location": crashes.loc[~located, "ST_CASE"].tolist(),
        "crashes_by_area": crashes["RUR_URBNAME"].value_counts().to_dict(),
    }
    crashes.to_csv(OUT / "fars_ga_2023_crashes.csv", index=False)
    (OUT / "fars_codes.json").write_text(
        json.dumps({n: code_table(t) for n, t in tables.items()}, indent=1) + "\n"
    )
    (OUT / "fars_checks.json").write_text(json.dumps(checks, indent=2) + "\n")
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
