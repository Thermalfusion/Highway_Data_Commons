"""Extract Georgia from the 2025 NBI (NTAD copy), check it, and pick a location for each bridge.

Writes nbi_ga_2025_bridges.csv, nbi_ga_2025_locations.csv and nbi_checks.json.

Linkage rule: use Items 16 and 17, not the decimal columns. Leave out a bridge when that point is more than 1 km outside
its coded county, unless it is a border bridge whose county code belongs to the neighboring
state named in Item 98A and the point matches that county.
"""

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.geo import meters_between, meters_outside_county
from pipeline.load_fars import GA_LAT, GA_LON, GEORGIA

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data/raw/NTAD_National_Bridge_Inventory_2025.csv"
PUBLISHED = ROOT / "data/reference/fhwa_2025_bridge_counts.json"
OUT = ROOT / "data/processed"

FIPS = {
    "01": "Alabama",
    "02": "Alaska",
    "04": "Arizona",
    "05": "Arkansas",
    "06": "California",
    "08": "Colorado",
    "09": "Connecticut",
    "10": "Delaware",
    "11": "District of Columbia",
    "12": "Florida",
    "13": "Georgia",
    "15": "Hawaii",
    "16": "Idaho",
    "17": "Illinois",
    "18": "Indiana",
    "19": "Iowa",
    "20": "Kansas",
    "21": "Kentucky",
    "22": "Louisiana",
    "23": "Maine",
    "24": "Maryland",
    "25": "Massachusetts",
    "26": "Michigan",
    "27": "Minnesota",
    "28": "Mississippi",
    "29": "Missouri",
    "30": "Montana",
    "31": "Nebraska",
    "32": "Nevada",
    "33": "New Hampshire",
    "34": "New Jersey",
    "35": "New Mexico",
    "36": "New York",
    "37": "North Carolina",
    "38": "North Dakota",
    "39": "Ohio",
    "40": "Oklahoma",
    "41": "Oregon",
    "42": "Pennsylvania",
    "44": "Rhode Island",
    "45": "South Carolina",
    "46": "South Dakota",
    "47": "Tennessee",
    "48": "Texas",
    "49": "Utah",
    "50": "Vermont",
    "51": "Virginia",
    "53": "Washington",
    "54": "West Virginia",
    "55": "Wisconsin",
    "56": "Wyoming",
    "72": "Puerto Rico",
    "78": "U.S. Virgin Islands",
}

MAX_METERS_OUTSIDE = 1000

# Lowest-level items in FHWA's NBI record format (fhwa.dot.gov/bridge/nbi/format.cfm).
FORMAT_ITEMS = [
    "001",
    "008",
    "005A",
    "005B",
    "005C",
    "005D",
    "005E",
    "002",
    "003",
    "004",
    "006A",
    "006B",
    "007",
    "009",
    "010",
    "011",
    "012",
    "013A",
    "013B",
    "016",
    "017",
    "019",
    "020",
    "021",
    "022",
    "026",
    "027",
    "028A",
    "028B",
    "029",
    "030",
    "031",
    "032",
    "033",
    "034",
    "035",
    "036A",
    "036B",
    "036C",
    "036D",
    "037",
    "038",
    "039",
    "040",
    "041",
    "042A",
    "042B",
    "043A",
    "043B",
    "044A",
    "044B",
    "045",
    "046",
    "047",
    "048",
    "049",
    "050A",
    "050B",
    "051",
    "052",
    "053",
    "054A",
    "054B",
    "055A",
    "055B",
    "056",
    "058",
    "059",
    "060",
    "061",
    "062",
    "063",
    "064",
    "065",
    "066",
    "067",
    "068",
    "069",
    "070",
    "071",
    "072",
    "075A",
    "075B",
    "076",
    "090",
    "091",
    "092A",
    "092B",
    "092C",
    "093A",
    "093B",
    "093C",
    "094",
    "095",
    "096",
    "097",
    "098A",
    "098B",
    "099",
    "100",
    "101",
    "102",
    "103",
    "104",
    "105",
    "106",
    "107",
    "108A",
    "108B",
    "108C",
    "109",
    "110",
    "111",
    "112",
    "113",
    "114",
    "115",
    "116",
]
# Unnumbered download-only fields in the same format page, and their NTAD names.
FORMAT_EXTRAS = {"FED_AGENCY", "SUBMITTED_BY", "BRIDGE_CONDITION", "LOWEST_RATING", "DECK_AREA"}

# Allowed codes from the Coding Guide: column -> (item, printed page, PDF page, codes)
SPOT_CHECKS = {
    "RECORD_TYPE_005A": ("5A Record type", 2, 13, "1 2 " + " ".join("ABCDEFGHIJKLMNOPQRSTUVWXYZ")),
    "OWNER_022": (
        "22 Owner",
        12,
        23,
        "01 02 03 04 11 12 21 25 26 27 31 32 60 61 62 63 64 66 67 68 69 70 71 72 73 74 75 76 80",
    ),
    "FUNCTIONAL_CLASS_026": ("26 Functional class", 13, 24, "01 02 06 07 08 09 11 12 14 16 17 19"),
    "DESIGN_LOAD_031": ("31 Design load", 16, 27, "0 1 2 3 4 5 6 7 8 9"),
    "OPEN_CLOSED_POSTED_041": ("41 Open, posted or closed", 23, 34, "A B D E G K P R"),
    "SERVICE_ON_042A": ("42A Service on bridge", 23, 34, "0 1 2 3 4 5 6 7 8 9"),
    "STRUCTURE_TYPE_043B": (
        "43B Type of design, main span",
        25,
        36,
        "00 01 02 03 04 05 06 07 08 09 10 11 12 13 14 15 16 17 18 19 21 22",
    ),
    "DECK_COND_058": ("58 Deck condition", 38, 49, "N 0 1 2 3 4 5 6 7 8 9"),
    "OPR_RATING_METH_063": ("63 Operating rating method", 42, 53, "1 2 3 4 5"),
    "BRIDGE_LEN_IND_112": ("112 NBIS bridge length", 73, 84, "Y N"),
}


def read_national() -> pd.DataFrame:
    return pd.read_csv(SOURCE, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def dms_to_degrees(s: pd.Series, degree_digits: int) -> pd.Series:
    """Items 16 and 17 are DDMMSSss and DDDMMSSss, with no separators."""
    s = s.str.zfill(degree_digits + 6)
    d = s.str[:degree_digits].astype(float)
    m = s.str[degree_digits : degree_digits + 2].astype(float)
    sec = s.str[degree_digits + 2 :].astype(float) / 100
    return d + m / 60 + sec / 3600


def locations(ga: pd.DataFrame) -> pd.DataFrame:
    lat, lon = dms_to_degrees(ga["LAT_016"], 2), -dms_to_degrees(ga["LONG_017"], 3)
    outside = meters_outside_county(lat, lon, ga["COUNTY_CODE_003"])
    # Item 98A is a 3-digit code: the neighboring state's FIPS code, then an FHWA region digit.
    neighbor = ga["OTHER_STATE_CODE_098A"].str.strip().str[:2]
    outside_neighbor = meters_outside_county(lat, lon, ga["COUNTY_CODE_003"], neighbor)
    far = outside > MAX_METERS_OUTSIDE
    border = far & (outside_neighbor <= MAX_METERS_OUTSIDE)
    status = np.select(
        [border, far],
        ["county code is the neighboring state's", "left out: point does not match county"],
        "ok",
    )
    return pd.DataFrame(
        {
            "STRUCTURE_NUMBER_008": ga["STRUCTURE_NUMBER_008"],
            "lat": lat.round(6),
            "lon": lon.round(6),
            "meters_outside_coded_county": outside.round(0).astype(int),
            "meters_from_decimal_columns": meters_between(
                lat, lon, ga["LATDD"].astype(float), ga["LONGDD"].astype(float)
            ).round(1),
            "status": status,
            "use_for_linkage": ~(far & ~border),
        }
    )


def column_check(columns: list[str]) -> dict:
    numbered = {}
    for c in columns:
        if m := re.search(r"_(\d{3}[A-Z]?)$", c):
            numbered[m.group(1)] = c
    return {
        "naming": "Coding Guide item numbers (for example STATE_CODE_001), not SNBI codes",
        "numbered_items_in_file": len(numbered),
        "format_items_missing_from_file": sorted(set(FORMAT_ITEMS) - set(numbered)),
        "numbered_columns_not_in_format": sorted(set(numbered) - set(FORMAT_ITEMS)),
        "format_extra_fields_missing_from_file": sorted(FORMAT_EXTRAS - set(columns)),
        "other_columns_not_in_format": [
            c for c in columns if c not in numbered.values() and c not in FORMAT_EXTRAS
        ],
    }


def spot_check(ga: pd.DataFrame) -> list[dict]:
    out = []
    for col, (item, page, pdf_page, allowed) in SPOT_CHECKS.items():
        counts = ga[col].value_counts()
        extra = {k: int(v) for k, v in sorted(counts.items()) if k not in allowed.split()}
        out.append(
            {
                "column": col,
                "item": item,
                "guide_page": page,
                "pdf_page": pdf_page,
                "codes_used": len(counts),
                "rows_with_codes_not_in_guide": sum(extra.values()),
                "codes_not_in_guide": extra,
            }
        )
    return out


def main() -> None:
    national = read_national()
    published = json.loads(PUBLISHED.read_text())
    by_state = national["STATE_CODE_001"].map(FIPS).value_counts().to_dict()
    ga = national[national["STATE_CODE_001"] == GEORGIA].reset_index(drop=True)

    lat, lon = ga["LATDD"].astype(float), ga["LONGDD"].astype(float)
    in_box = lat.between(*GA_LAT) & lon.between(*GA_LON)
    # LATDD/LONGDD are not in FHWA's format and don't always match Items 16 and 17
    item_lat, item_lon = dms_to_degrees(ga["LAT_016"], 2), -dms_to_degrees(ga["LONG_017"], 3)
    gap = meters_between(item_lat, item_lon, lat, lon)
    item_out = meters_outside_county(item_lat, item_lon, ga["COUNTY_CODE_003"])
    decimal_out = meters_outside_county(lat, lon, ga["COUNTY_CODE_003"])
    over_1km = gap > 1000

    loc = locations(ga)
    left_out = loc[~loc["use_for_linkage"]]

    checks = {
        "source": SOURCE.name,
        "national_rows": len(national),
        "national_rows_published_by_fhwa": published["total"],
        "states_and_territories_compared": len(published["states"]),
        "states_where_counts_differ": {
            s: [by_state.get(s, 0), published["states"].get(s, 0)]
            for s in set(by_state) | set(published["states"])
            if by_state.get(s, 0) != published["states"].get(s, 0)
        },
        "georgia_rows": len(ga),
        "georgia_rows_published_by_fhwa": published["states"]["Georgia"],
        "georgia_record_types": ga["RECORD_TYPE_005A"].value_counts().to_dict(),
        "georgia_meeting_nbis_bridge_length": int((ga["BRIDGE_LEN_IND_112"] == "Y").sum()),
        "georgia_culverts_included": int((ga["STRUCTURE_TYPE_043B"] == "19").sum()),
        "duplicate_structure_numbers": int(ga["STRUCTURE_NUMBER_008"].str.strip().duplicated().sum()),
        "bridges_with_decimal_coordinates_inside_georgia_box": int(in_box.sum()),
        "coordinates": {
            "items_16_17_inside_georgia_box": int(
                (item_lat.between(*GA_LAT) & item_lon.between(*GA_LON)).sum()
            ),
            "median_gap_meters": round(float(np.median(gap)), 1),
            "bridges_with_gap_over_meters": {
                str(t): int((gap > t).sum()) for t in (50, 100, 250, 1000, 5000)
            },
            "over_1000_m_outside_coded_county": {
                "items_16_17": int((item_out > 1000).sum()),
                "decimal_columns": int((decimal_out > 1000).sum()),
            },
            "where_gap_over_1000_m": {
                "bridges": int(over_1km.sum()),
                "items_16_17_over_250_m_outside_county": int((item_out[over_1km] > 250).sum()),
                "decimal_columns_over_250_m_outside_county": int((decimal_out[over_1km] > 250).sum()),
            },
        },
        "linkage_rule": {
            "coordinates": "Items 16 and 17",
            "bridges_flagged_by_county_test": int((loc["status"] != "ok").sum()),
            "border_bridges_kept": int(loc["status"].str.startswith("county code").sum()),
            "bridges_left_out": left_out.set_index("STRUCTURE_NUMBER_008")[
                "meters_outside_coded_county"
            ].to_dict(),
            "bridges_available_for_linkage": int(loc["use_for_linkage"].sum()),
        },
        "bridges_by_area_item_26": {
            "Rural": int(ga["FUNCTIONAL_CLASS_026"].isin(["01", "02", "06", "07", "08", "09"]).sum()),
            "Urban": int(ga["FUNCTIONAL_CLASS_026"].isin(["11", "12", "14", "16", "17", "19"]).sum()),
        },
        "columns": column_check(list(ga.columns)),
        "columns_blank_in_every_georgia_row": [c for c in ga.columns if (ga[c].str.strip() == "").all()],
        "coding_guide_spot_check": spot_check(ga),
    }
    ga.to_csv(OUT / "nbi_ga_2025_bridges.csv", index=False)
    loc.to_csv(OUT / "nbi_ga_2025_locations.csv", index=False)
    (OUT / "nbi_checks.json").write_text(json.dumps(checks, indent=2) + "\n")
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
