"""DCAT-US 1.1 export: catalog metadata plus the reviewed datasheet fields.

bureauCode and programCode are omitted because only federal agencies have them.
"""

SITE = "https://highway-data-commons.pages.dev"
WORKS = "https://www.usa.gov/government-works"  # license given in the U.S. DOT catalog records for NBI

# Values come from the agency records named in the comments.
META = {
    "nbi": {
        "title": "Georgia bridges",
        "short": "Bridge",
        "dcat_title": "National Bridge Inventory, 2025: Georgia records",
        "about": "Location, design, traffic and condition of every highway bridge on public roads, reported by States, Federal agencies and Tribal governments.",
        "publisher": "Federal Highway Administration",
        "parent": "U.S. Department of Transportation",
        "edition": "National Bridge Inventory, 2025, as of June 20, 2025 (Bureau of Transportation Statistics copy)",
        "guide": "Recording and Coding Guide, FHWA-PD-96-001 (1995)",
        "guide_file": "data/docs/mtguide.pdf",
        "data_file": "data/raw/NTAD_National_Bridge_Inventory_2025.csv",
        "keyword": [
            "bridges",
            "inspection",
            "condition",
            "structures",
            "Georgia",
        ],  # DOT catalog record DOT-693
        "modified": "2025-06-20",
        "temporal": "2025-06-20/2025-06-20",  # NTAD metadata record, Abstract
        "contact": {
            "fn": "National Bridge and Tunnel Inventory Team, FHWA",
            "hasEmail": "mailto:NBTIS_Support@dot.gov",
        },  # NTAD record
        "license": WORKS,
    },
    "fars": {
        "title": "Georgia fatal crashes",
        "short": "Crash",
        "dcat_title": "Fatality Analysis Reporting System, 2023 Final File: Georgia records",
        "about": "Every motor vehicle crash on a public road in which someone died within 30 days, with details of the crash, vehicles and people.",
        "publisher": "National Highway Traffic Safety Administration",
        "parent": "U.S. Department of Transportation",
        "edition": "Fatality Analysis Reporting System, 2023 Final File, released April 1, 2026",
        "guide": "Analytical User's Manual, 1975-2024 (DOT HS 813 794)",
        "guide_file": "data/docs/FARS_Manual_813794.pdf",
        "data_file": "data/raw/FARS2023NationalCSV.zip",
        "keyword": [
            "crash",
            "fatal",
            "FARS",
            "vehicle",
            "traffic safety",
            "Georgia",
        ],  # DOT catalog record 25.3
        "modified": "2026-04-01",
        "temporal": "2023-01-01/2023-12-31",  # 2023 release notes
        "contact": {"fn": "National Highway Traffic Safety Administration", "hasEmail": None},
        "license": None,  # the official catalog records for FARS state no license
    },
}
LANDING = {
    "nbi": "https://ngda-transportation-geoplatform.hub.arcgis.com/datasets/usdot::national-bridge-inventory",
    "fars": "https://www.nhtsa.gov/file-downloads?p=nhtsa/downloads/FARS/",
}


def record(ds: str, review: dict, tally: dict, sources: dict) -> dict:
    m = META[ds]
    contact = {
        "@type": "vcard:Contact",
        "fn": m["contact"]["fn"],
        # DCAT-US needs an email. Where the agency record has no working one, point to this project.
        "hasEmail": m["contact"]["hasEmail"] or "mailto:info@kaneaconsults.com",
    }
    if not m["contact"]["hasEmail"]:
        contact["fn"] = "KANEA LLC (maintainer of this datasheet, not of the data)"
    data = sources[m["data_file"]]
    dataset = {
        "@type": "dcat:Dataset",
        "identifier": f"{SITE}/datasheet-{ds}.html",
        "title": m["dcat_title"],
        "description": m["about"],
        "keyword": m["keyword"],
        "modified": m["modified"],
        "publisher": {
            "@type": "org:Organization",
            "name": m["publisher"],
            "subOrganizationOf": {"@type": "org:Organization", "name": m["parent"]},
        },
        "contactPoint": contact,
        "accessLevel": "public",
        "spatial": "Georgia, United States",
        "temporal": m["temporal"],
        "accrualPeriodicity": "R/P1Y",
        "language": ["en"],
        "landingPage": LANDING[ds],
        "describedBy": sources[m["guide_file"]]["source"],
        "describedByType": "text/html",
        "distribution": [{"@type": "dcat:Distribution", "title": data["title"], "accessURL": data["source"]}],
        "references": [f"{SITE}/profile-{ds}.html", f"{SITE}/linkage.html"],
    }
    if m["license"]:
        dataset["license"] = m["license"]
    keys = (
        "field",
        "label",
        "question",
        "status",
        "verified_value",
        "ai_draft",
        "ai_citations",
        "reviewer_source",
        "note",
        "verified_at",
    )
    return {
        "@context": "https://project-open-data.cio.gov/v1.1/schema/catalog.jsonld",
        "@type": "dcat:Catalog",
        "conformsTo": "https://project-open-data.cio.gov/v1.1/schema",
        "describedBy": "https://project-open-data.cio.gov/v1.1/schema/catalog.json",
        "dataset": [dataset],
        "datasheet": {
            "notice": "Prototype built by KANEA LLC, December 2026. Public data only. Not an official FHWA or NHTSA product.",
            "review_complete": tally["reviewed"] == tally["fields"],
            "tally": tally,
            "drafted_by": review["model"],
            "reviewer": review["reviewer"] if tally["reviewed"] else None,
            "fields": [{k: f[k] for k in keys} for f in review["fields"]],
        },
    }
