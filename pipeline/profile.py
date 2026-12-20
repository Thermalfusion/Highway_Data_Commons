"""Completeness profiles for both datasets, written to profile_nbi.json and profile_fars.json.

"Not known" means blank, or a code the official guide defines as unknown, not reported or not
evaluated. Records a field does not apply to are excluded from its total.
Run load_nbi and load_fars first.
"""

import json
import zipfile
from pathlib import Path

import pandas as pd

from pipeline.load_fars import GEORGIA, NOT_KNOWN, ZIP

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/processed"

# Percent not known. Our own cutoffs, not an official standard.
READY, CARE = 5, 25


def share(mask: pd.Series) -> dict:
    n, of = int(mask.sum()), len(mask)
    assert of, "empty group"
    s = {"n": n, "of": of, "pct": 100 * n / of}
    return {**s, "text": p(s)}


def p(s: dict) -> str:
    if 0 < s["pct"] < 0.05:
        return "<0.1%"
    return f"{s['pct']:.1f}%" if s["n"] else "0%"


def split(mask: pd.Series, groups: pd.Series, order: list[str]) -> list[dict]:
    return [share(mask[groups == g]) for g in order]


def verdict(row: dict) -> str:
    pct = round(row["all"]["pct"], 1)
    if pct > CARE:
        return "gap"
    return "care" if pct > READY or row.get("caution") else "ready"


OWNERS = {"01": "State", "02": "County", "04": "City"}
ERAS = ["Before 1960", "1960 to 1979", "1980 to 1999", "2000 or later"]


def nbi() -> dict:
    d = pd.read_csv(OUT / "nbi_ga_2025_bridges.csv", dtype=str, keep_default_na=False)
    loc = pd.read_csv(OUT / "nbi_ga_2025_locations.csv", dtype=str, keep_default_na=False)
    assert (d["STRUCTURE_NUMBER_008"] == loc["STRUCTURE_NUMBER_008"]).all()
    d = d.apply(lambda s: s.str.strip())
    area = (
        d["FUNCTIONAL_CLASS_026"]
        .isin(["01", "02", "06", "07", "08", "09"])
        .map({True: "Rural", False: "Urban"})
    )
    owner = d["OWNER_022"].map(OWNERS).fillna("Other owners")
    era = pd.cut(d["YEAR_BUILT_027"].astype(int), [0, 1959, 1979, 1999, 9999], labels=ERAS).astype(str)
    culvert = d["STRUCTURE_TYPE_043B"] == "19"
    water = (d["SCOUR_CRITICAL_113"] != "N") & ~culvert
    base = d["BASE_HWY_NETWORK_012"] == "1"
    everyone = pd.Series(True, index=d.index)

    def blank(col):
        return d[col] == ""

    def zeros(col):  # also true for blanks
        return d[col].str.fullmatch(r"0*")

    no_scour = d["SCOUR_CRITICAL_113"].isin(["U", "6"])
    condition = d["SUPERSTRUCTURE_COND_059"].where(~culvert, d["CULVERT_COND_062"])

    fields = [  # label, item, guide page, records it applies to, not-known test, how it is coded
        (
            "Scour evaluation (erosion at foundations)",
            "113",
            75,
            water,
            no_scour,
            "Bridges over water, not counting culverts",
            "Code U (unknown foundation, not evaluated) or 6 (not evaluated)",
        ),
        (
            "State route ID for linking to other road data",
            "13A",
            8,
            base,
            zeros("LRS_INV_ROUTE_013A"),
            "Bridges whose route is on the Base Highway Network (Item 12)",
            "Blank or all zeros",
        ),
        (
            "Design load",
            "31",
            16,
            everyone,
            d["DESIGN_LOAD_031"].eq("0") | blank("DESIGN_LOAD_031"),
            "All bridges",
            "Code 0 (other or unknown; the code does not separate the two)",
        ),
        (
            "Truck share of traffic",
            "109",
            72,
            everyone,
            blank("PERCENT_ADT_TRUCK_109"),
            "All bridges",
            "Blank",
        ),
        (
            "Latitude and longitude",
            "16 and 17",
            "8 to 9",
            everyone,
            zeros("LAT_016") | zeros("LONG_017"),
            "All bridges",
            "Blank or all zeros",
        ),
        (
            "Superstructure or culvert condition",
            "59 and 62",
            "39 and 41",
            everyone,
            condition.isin(["", "N"]),
            "All bridges (Item 62 for culverts, Item 59 for the rest)",
            "Blank or N where a rating is expected",
        ),
        ("Year built", "27", 13, everyone, zeros("YEAR_BUILT_027"), "All bridges", "Blank or zero"),
        ("Average daily traffic", "29", 15, everyone, blank("ADT_029"), "All bridges", "Blank"),
    ]
    rows = []
    for label, item, page, applies, unknown, who, how in fields:
        m = unknown[applies]
        rows.append(
            {
                "label": label,
                "code": f"Item {item}",
                "source": f"Coding Guide p. {page}",
                "applies_to": who,
                "not_known_when": how,
                "all": share(m),
                "values": split(m, area[applies], ["Rural", "Urban"]),
            }
        )
    by = {r["code"]: r for r in rows}
    scour, route = by["Item 113"], by["Item 13A"]

    scour_owner = split(no_scour[water], owner[water], ["State", "County", "City", "Other owners"])
    truck1 = d["PERCENT_ADT_TRUCK_109"] == "1"
    truck_owner = split(truck1, owner, ["State", "County", "City", "Other owners"])
    moved = loc["meters_from_decimal_columns"].astype(float) > 100
    moved_era = split(moved, era, ERAS)
    by["Item 109"]["caution"] = f"Rarely blank, but {p(share(truck1))} of bridges carry the same value, 1%"
    by["Item 16 and 17"]["caution"] = (
        f"Never blank, but {p(share(moved))} of bridges are more than 100 m "
        "from the file's other set of coordinates"
    )
    assert by["Item 16 and 17"]["all"]["n"] == 0
    assert scour_owner[1]["pct"] > scour_owner[0]["pct"] and scour_owner[2]["pct"] > scour_owner[0]["pct"]
    assert moved_era[3]["pct"] < min(e["pct"] for e in moved_era[:3])

    groups = ["State", "County", "City", "Other owners"]
    return {
        "dataset": "nbi",
        "title": "Georgia bridges",
        "name": "National Bridge Inventory, 2025",
        "records": f"{len(d):,} bridges: {int((area == 'Rural').sum()):,} rural and {int((area == 'Urban').sum()):,} urban",
        "lead": (
            f"Every Georgia bridge record has a condition rating, a year built and a traffic figure. "
            f"The largest gap is scour, the erosion of soil around a bridge's foundations: {p(scour['all'])} of "
            "bridges over water, not counting culverts, have no evaluation on record."
        ),
        "fields": rows,
        "charts": [
            {
                "id": "area",
                "title": "Scour and route ID are the main gaps, in rural and urban areas alike",
                "measure": "Share of applicable bridges where the field is not known",
                "axis": 100,
                "series": ["Rural", "Urban"],
                "rows": rows,
                "meaning": (
                    f"Rural and urban gaps are similar for route ID ({p(route['values'][0])} and "
                    f"{p(route['values'][1])}), so location alone does not explain which bridges have incomplete records."
                ),
                "note": (
                    "Rural or urban comes from Item 26. Culverts are left out of the scour row because the Guide lets "
                    "low-risk culverts be coded as stable (p. D-10), which would hide the gap."
                ),
            },
            {
                "id": "scour-owner",
                "title": "Most county and city bridges over water have no scour evaluation",
                "measure": "Share of bridges over water, not counting culverts, coded “not evaluated” for scour (Item 113, codes U and 6)",
                "axis": 100,
                "series": None,
                "rows": [{"label": g, "values": [v]} for g, v in zip(groups, scour_owner)],
                "meaning": (
                    f"The gap is {p(scour_owner[1])} for county bridges and {p(scour_owner[2])} for city bridges, "
                    f"against {p(scour_owner[0])} for State bridges, so a statewide scour study would say least about local bridges."
                ),
                "note": "A missing evaluation is a gap in the data. It does not mean the bridge is unsafe. Owner comes from Item 22.",
            },
            {
                "id": "truck",
                "title": "Truck traffic is filled in, but usually with the same value",
                "measure": "Share of bridges where trucks are recorded as exactly 1% of traffic (Item 109)",
                "axis": 100,
                "series": None,
                "rows": [{"label": g, "values": [v]} for g, v in zip(groups, truck_owner)],
                "meaning": (
                    f"{p(share(truck1))} of Georgia bridges carry the same value, so do not read this field "
                    "as a local truck count."
                ),
                "note": (
                    "The Guide allows an average for the road category when no count is available (p. 72). "
                    "The file does not say which values are estimates."
                ),
            },
            {
                "id": "coordinates",
                "title": "Older bridges are more likely to have two conflicting locations",
                "measure": "Share of bridges where the file's two sets of coordinates are more than 100 m apart, by year built",
                "axis": 25,
                "series": None,
                "rows": [{"label": g, "values": [v]} for g, v in zip(ERAS, moved_era)],
                "meaning": (
                    f"Only {p(moved_era[3])} of bridges built since 2000 have conflicting locations, against "
                    f"{p(share(moved))} of all bridges, so check older bridges before any close-range location matching."
                ),
                "note": (
                    "Compares Items 16 and 17 with the decimal columns in the National Transportation Atlas Database copy. "
                    "Our crash linkage uses Items 16 and 17."
                ),
            },
        ],
    }


# column: (table, label, manual page, not-known codes, does-not-apply codes, drivers only, applies to)
FARS_FIELDS = {
    "TRAV_SP": ("vehicle", "Travel speed", 165, ["998", "999"], [], False, "Vehicles in transport"),
    "DRUGS": ("person", "Police-reported drug involvement", 319, ["8", "9"], [], True, "Drivers"),
    "P_CRASH3": (
        "vehicle",
        "Driver's attempt to avoid the crash",
        239,
        ["99"],
        ["0"],
        False,
        "Vehicles with a driver",
    ),
    "VTRAFCON": (
        "vehicle",
        "Traffic control device",
        "230 to 231",
        ["97", "99"],
        [],
        False,
        "Vehicles in transport",
    ),
    "DRINKING": ("person", "Police-reported alcohol involvement", 313, ["8", "9"], [], True, "Drivers"),
    "HOSP_HR": (
        "accident",
        "Hour the ambulance reached a hospital",
        87,
        ["99"],
        ["88"],
        False,
        "Crashes, except where no one was transported",
    ),
    "REST_USE": (
        "person",
        "Seat belt or restraint use",
        "303 to 304",
        ["98", "99"],
        ["96"],
        False,
        "Motor vehicle occupants",
    ),
    "NOT_HOUR": (
        "accident",
        "Hour emergency medical services were notified",
        83,
        ["99"],
        ["88"],
        False,
        "Crashes, except where none were notified",
    ),
    "L_STATUS": (
        "vehicle",
        "Driver license status",
        "203 to 205",
        ["9"],
        ["7"],
        False,
        "Vehicles with a driver",
    ),
    "ALC_STATUS": ("person", "Whether an alcohol test was given", 314, ["8", "9"], [], True, "Drivers"),
    "AGE": ("person", "Age", 296, ["998", "999"], [], False, "All people in the crash"),
    "VSPD_LIM": ("vehicle", "Speed limit", 225, ["98", "99"], [], False, "Vehicles in transport"),
    "WEATHER": ("accident", "Weather", 79, ["98", "99"], [], False, "All crashes"),
    "LGT_COND": ("accident", "Light condition", 78, ["8", "9"], [], False, "All crashes"),
}
LIGHT = {"1": "Daylight", "3": "Dark, lighted road", "2": "Dark, unlighted road"}


def read_all_states(name: str) -> pd.DataFrame:
    with zipfile.ZipFile(ZIP) as z, z.open(f"FARS2023NationalCSV/{name}.csv") as f:
        return pd.read_csv(
            f, dtype=str, keep_default_na=False, encoding="utf-8-sig", encoding_errors="replace"
        )


def fars() -> dict:
    tables = {n: read_all_states(n) for n in ("accident", "vehicle", "person")}
    crashes = tables["accident"].set_index("ST_CASE")
    assert crashes["STATE"].nunique() == 51  # 50 States and the District of Columbia
    ga_crashes = crashes[crashes["STATE"] == GEORGIA]
    assert ga_crashes["RUR_URB"].isin(["1", "2"]).all()

    rows, nation, light = [], [], {}
    for col, (table, label, page, unknown, skip, drivers, who) in FARS_FIELDS.items():
        t = tables[table]
        t = t[~t[col].isin(skip)]
        if col == "HOSP_HR":  # hour 99 also covers "officially cancelled" (minute 97, manual p. 87 to 88)
            t = t[t["HOSP_MN"] != "97"]
        if drivers:
            t = t[t["PER_TYP"] == "1"]
        # fail if the file's labels disagree with our codes
        assert t.loc[t[col].isin(unknown), col + "NAME"].str.strip().str.match(NOT_KNOWN).all(), col
        m, ga = t[col].isin(unknown), t["STATE"] == GEORGIA
        g = t[ga]
        area = g["ST_CASE"].map(ga_crashes["RUR_URB"]).map({"1": "Rural", "2": "Urban"})
        row = {
            "label": label,
            "code": col,
            "source": f"Analytical User's Manual p. {page}",
            "applies_to": who,
            "not_known_when": "Code " + " or ".join(unknown),
            "all": share(m[ga]),
            "values": split(m[ga], area, ["Rural", "Urban"]),
        }
        rows.append(row)
        nation.append({"label": label, "code": col, "values": [row["all"], share(m[~ga])]})
        light[col] = split(m[ga], g["ST_CASE"].map(ga_crashes["LGT_COND"]).map(LIGHT), list(LIGHT.values()))
    rows.sort(key=lambda r: -r["all"]["pct"])
    nation.sort(key=lambda r: r["values"][1]["pct"] - r["values"][0]["pct"])
    by, nat = {r["code"]: r for r in rows}, {r["code"]: r["values"] for r in nation}
    speed, ems, belt = by["TRAV_SP"], by["NOT_HOUR"], by["REST_USE"]
    better = sum(round(a["pct"], 1) < round(b["pct"], 1) for a, b in nat.values())
    for r in (ems, belt, by["L_STATUS"]):
        assert r["values"][1]["pct"] > r["values"][0]["pct"]
    assert light["NOT_HOUR"][1]["pct"] > max(light["NOT_HOUR"][0]["pct"], light["NOT_HOUR"][2]["pct"])
    assert light["REST_USE"][1]["pct"] > max(light["REST_USE"][0]["pct"], light["REST_USE"][2]["pct"])
    lit = ga_crashes[ga_crashes["LGT_COND"] == "3"]
    other_light = int((~ga_crashes["LGT_COND"].isin(list(LIGHT))).sum())
    rural, urban = (int((ga_crashes["RUR_URB"] == c).sum()) for c in "12")

    return {
        "dataset": "fars",
        "title": "Georgia fatal crashes",
        "name": "Fatality Analysis Reporting System, 2023 Final File",
        "records": f"{len(ga_crashes):,} fatal crashes: {rural:,} rural and {urban:,} urban",
        "lead": (
            f"Georgia's fatal crash records are nearly complete for weather, light, speed limit and age. Travel speed "
            f"is the largest gap: it is not known for {p(speed['all'])} of vehicles."
        ),
        "fields": rows,
        "charts": [
            {
                "id": "area",
                "title": "Travel speed is almost never known, in rural or urban crashes",
                "measure": "Share of applicable Georgia records where the field is not known",
                "axis": 100,
                "series": ["Rural", "Urban"],
                "rows": rows,
                "meaning": (
                    f"Urban records have the larger gaps for emergency notification time ({p(ems['values'][1])} urban, "
                    f"{p(ems['values'][0])} rural) and restraint use ({p(belt['values'][1])} urban, {p(belt['values'][0])} rural), "
                    "so do not assume rural data are the weaker data."
                ),
                "note": "Rural or urban is the crash file's own classification (RUR_URB, manual p. 55).",
            },
            {
                "id": "light",
                "title": "Some gaps are widest on lighted roads after dark",
                "measure": "Share of applicable Georgia records where the field is not known, by light condition",
                "axis": 25,
                "series": None,
                "panels": [
                    {
                        "label": by[c]["label"],
                        "rows": [{"label": k, "values": [v]} for k, v in zip(LIGHT.values(), light[c])],
                    }
                    for c in ("NOT_HOUR", "REST_USE", "L_STATUS")
                ],
                "meaning": (
                    f"Emergency notification time is not known for {p(light['NOT_HOUR'][1])} of crashes on lighted roads after dark, "
                    f"against {p(light['NOT_HOUR'][0])} in daylight, so studies of night-time response should report how many records they drop."
                ),
                "note": (
                    f"{int((lit['RUR_URB'] == '2').sum())} of the {len(lit)} crashes on lighted roads after dark were urban, so part of this pattern "
                    f"may be an urban pattern. {other_light} crashes at dawn, at dusk or with unknown lighting are left out."
                ),
            },
            {
                "id": "nation",
                "title": "Georgia records some fields better than the rest of the country, and some worse",
                "measure": "Share of applicable records where the field is not known",
                "axis": 100,
                "series": ["Georgia", "Other 49 States and DC"],
                "rows": nation,
                "meaning": (
                    f"Georgia has the smaller gap in {better} of these {len(nat)} fields, including emergency notification time "
                    f"({p(nat['NOT_HOUR'][0])} against {p(nat['NOT_HOUR'][1])}), but a larger one for travel speed "
                    f"({p(nat['TRAV_SP'][0])} against {p(nat['TRAV_SP'][1])}), so a national completeness figure can mislead for one State."
                ),
                "note": "The second group pools all records outside Georgia, so States with more fatal crashes count for more. "
                "Fields run from the one where Georgia does worst by comparison to the one where it does best.",
            },
        ],
    }


def main() -> None:
    for build in (nbi, fars):
        out = build()
        for r in out["fields"]:
            r["fit"] = verdict(r)
        out["cutoffs"] = {"ready": READY, "care": CARE}
        path = OUT / f"profile_{out['dataset']}.json"
        path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
        print(f"\n{out['records']}\n{out['lead']}")
        for r in out["fields"]:
            print(
                f"  {r['all']['pct']:5.1f}%  {r['fit']:5}  {r['label']}  {[(v['n'], v['of'], round(v['pct'], 1)) for v in r['values']]}"
            )
        for c in out["charts"]:
            print(f"- {c['title']}\n    {c['meaning']}")


if __name__ == "__main__":
    main()
