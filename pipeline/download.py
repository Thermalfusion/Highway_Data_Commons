"""Fetch the source files and record their size and SHA-256 in data/processed/sources.json.

ROSA P and crashstats block scripts, so the files in MANUAL have to be saved from a browser.
"""

import hashlib
import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
AUTO = {
    "data/raw/FARS2023NationalCSV.zip": {
        "title": "Fatality Analysis Reporting System (FARS), 2023 Final File, national CSV",
        "publisher": "National Highway Traffic Safety Administration",
        "source": "https://static.nhtsa.gov/nhtsa/downloads/FARS/2023/National/FARS2023NationalCSV.zip",
        "release_date": "2026-04-01",
    },
    "data/docs/FARS2023_Release_Notes.txt": {
        "title": "FARS 2023 Release Notes",
        "publisher": "National Highway Traffic Safety Administration",
        "source": "https://static.nhtsa.gov/nhtsa/downloads/FARS/2023/FARS2023%20Release%20Notes.txt",
    },
    "data/docs/NTAD_NBI_metadata.xml": {
        "title": "National Bridge Inventory, NTAD metadata record (FGDC)",
        "publisher": "Bureau of Transportation Statistics",
        "source": "https://www.arcgis.com/sharing/rest/content/items/"
        "bd1b6ee967134ea68fac351cef461b5e/info/metadata/metadata.xml",
    },
    "data/docs/DOT_catalog.json": {
        "title": "U.S. DOT public data catalog (DCAT-US), used for the FARS record DOT-25",
        "publisher": "U.S. Department of Transportation",
        "source": "https://data.transportation.gov/data.json",
    },
    "data/raw/cb_2023_us_county_500k.zip": {
        "title": "Cartographic Boundary File, counties, 2023, 1:500,000",
        "publisher": "U.S. Census Bureau",
        "source": "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_500k.zip",
        "note": "Used only to test whether bridge coordinates fall in the county coded for the bridge.",
    },
}
MANUAL = {
    "data/raw/NTAD_National_Bridge_Inventory_2025.csv": {
        "title": "National Bridge Inventory, National Transportation Atlas Database (NTAD) copy",
        "publisher": "Bureau of Transportation Statistics, from Federal Highway Administration data",
        "source": "https://ngda-transportation-geoplatform.hub.arcgis.com/datasets/usdot::national-bridge-inventory",
        "data_as_of": "2025-06-20",
        "retrieved": "2026-12-19",
        "note": "FHWA's own download site (fhwa.dot.gov) timed out from our network, in scripts and "
        "in a browser, so we used the copy published by BTS. Row counts match FHWA's "
        "published 2025 counts for every State and territory; see "
        "data/processed/nbi_checks.json.",
    },
    "data/docs/mtguide.pdf": {
        "title": "Recording and Coding Guide for the Structure Inventory and Appraisal of the "
        "Nation's Bridges",
        "publisher": "Federal Highway Administration",
        "report_number": "FHWA-PD-96-001",
        "publication_date": "1995-12",
        "source": "https://rosap.ntl.bts.gov/view/dot/38886",
        "retrieved": "2026-12-19",
        "note": "Downloaded from the DOT library (ROSA P) because fhwa.dot.gov timed out.",
    },
    "data/docs/FARS_Manual_813794.pdf": {
        "title": "Fatality Analysis Reporting System Analytical User's Manual, 1975-2024",
        "publisher": "National Highway Traffic Safety Administration",
        "report_number": "DOT HS 813 794",
        "publication_date": "2026-04",
        "source": "https://crashstats.nhtsa.dot.gov/Api/Public/ViewPublication/813794",
        "retrieved": "2026-12-19",
        "note": "NHTSA's 2023 release notes name this edition as the guide for the 2023 Final File.",
    },
}


def fetch(url: str, dest: Path) -> None:
    part = dest.with_name(dest.name + ".part")
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with part.open("wb") as f:
            for block in r.iter_content(1 << 20):
                f.write(block)
    part.replace(dest)


def main() -> None:
    record = {}
    for name, info in {**AUTO, **MANUAL}.items():
        path = ROOT / name
        if not path.exists() and name in AUTO:
            fetch(info["source"], path)
        if path.exists():
            with path.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            size = path.stat().st_size
            record[name] = {**info, "bytes": size, "sha256": digest}
            print(f"ok       {name}  {size:,} bytes")
        else:
            print(f"MISSING  {name}  download by hand from {info['source']}")
    out = ROOT / "data/processed/sources.json"
    out.write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
