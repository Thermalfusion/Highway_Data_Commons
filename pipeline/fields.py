"""Datasheet fields: DCAT-US core metadata plus questions from "Datasheets for Datasets".

Search phrases name topics only, so they don't leak answers to the model.
"""

DATASETS = {
    "nbi": {
        "name": "National Bridge Inventory (NBI), 2025 data, Georgia highway bridges",
        "context": "One year of NBI data submitted in the Coding Guide format, taken from the "
        "National Transportation Atlas Database (NTAD) copy, limited to Georgia.",
    },
    "fars": {
        "name": "Fatality Analysis Reporting System (FARS), 2023 Final File, Georgia crashes",
        "context": "The 2023 FARS Final File, national CSV download, limited to crashes in Georgia.",
    },
}

# key: (label, group, question, search phrases)
FIELDS = {
    "title": (
        "Title",
        "Identification",
        "What is the official title of the dataset?",
        ["title of the dataset", "citation title"],
    ),
    "description": (
        "Description",
        "Identification",
        "What does the dataset contain and why does it exist?",
        ["introduction purpose of the data", "dataset describes", "census of records data base purpose"],
    ),
    "publisher": (
        "Publisher",
        "Identification",
        "Which agency publishes the dataset? Name the parent department or distributor if stated.",
        ["publisher agency organization", "directed by administration department"],
    ),
    "contact": (
        "Contact",
        "Identification",
        "Who should users contact with questions about the data? Give name, email and phone if stated.",
        ["contact email phone questions", "point of contact"],
    ),
    "access_url": (
        "Access URL",
        "Access",
        "What web address leads to the dataset's page or access point?",
        ["landing page web address", "available at website access data"],
    ),
    "download_url": (
        "Download URL",
        "Access",
        "What web address is given for downloading the data files?",
        ["download URL data files", "distribution download ftp"],
    ),
    "format": (
        "Format",
        "Access",
        "In what file formats is the data distributed?",
        ["file format CSV SAS spreadsheet geodatabase", "data files format distribution"],
    ),
    "license": (
        "License and access rights",
        "Access",
        "What license, copyright status, access rights or use restrictions apply?",
        ["license copyright public use restrictions", "access level public unrestricted"],
    ),
    "temporal_coverage": (
        "Temporal coverage",
        "Coverage",
        "What time period does this data release cover, and what release status does it have?",
        ["as of date time period year of data", "release of the final file annual file year"],
    ),
    "spatial_coverage": (
        "Spatial coverage",
        "Coverage",
        "What geographic area does the full national dataset cover? (We use only the Georgia part, but "
        "describe the full dataset here.)",
        ["States District of Columbia Puerto Rico coverage", "geographic extent nation's bridges"],
    ),
    "update_frequency": (
        "Update frequency",
        "Coverage",
        "How often is the data updated or released, and on what schedule?",
        ["submitted annually each year schedule", "annual release file replaced updated"],
    ),
    "record_unit": (
        "Record unit",
        "Structure",
        "What does one row (record) represent? If there are several files, say what one row is in the main ones.",
        ["one record per", "data file contains one record for each", "record type on under structure"],
    ),
    "key_fields": (
        "Key fields and their meaning",
        "Structure",
        "Which fields identify a record, and which others are most important for analysis? List 5 to 8 fields "
        "with their names or item numbers and what each one means.",
        [
            "structure number unique identification",
            "consecutive number state case identifier",
            "condition rating deck superstructure",
            "functional classification rural urban",
            "light condition atmospheric conditions",
            "average daily traffic year built owner",
        ],
    ),
    "location_method": (
        "Location referencing method",
        "Structure",
        "How are locations recorded? Cover coordinates, their format, and any route or milepoint reference.",
        [
            "latitude longitude degrees minutes seconds",
            "global position coordinates",
            "milepoint kilometer point linear referencing route",
            "county city trafficway identifier",
        ],
    ),
    "collection_method": (
        "Collection method",
        "Collection",
        "How is the data collected, and from what original sources?",
        [
            "data are obtained from documents police crash reports",
            "inspection of bridges recorded by inspectors",
            "gathering coding transmitting data",
        ],
    ),
    "collector": (
        "Who collects it",
        "Collection",
        "Who collects and submits the data?",
        [
            "States submit data responsible for collecting",
            "trained State employees analysts",
            "agencies recording coding",
        ],
    ),
    "limitations": (
        "Known limitations and biases",
        "Quality",
        "What limitations, gaps, changes over time or cautions does the documentation state?",
        [
            "limitations caution users should",
            "special notes for analysts",
            "unknown not reported missing data",
            "minimum precision not mandatory acceptable",
            "changes in coding over years not comparable",
        ],
    ),
    "quality_checks": (
        "Quality checks applied",
        "Quality",
        "What quality control or validation is applied to the data?",
        [
            "quality checks consistency acceptable range",
            "quality control completeness accuracy",
            "edit checks data validation",
        ],
    ),
    "privacy": (
        "Privacy protections",
        "Quality",
        "What privacy protections apply, and does the data contain personal information?",
        ["personal identifying information names addresses Privacy Act", "confidential suppressed"],
    ),
    "recommended_uses": (
        "Recommended uses",
        "Use",
        "What uses does the documentation say the data is meant for?",
        [
            "data used to identify highway safety problem",
            "used to meet reporting requirements",
            "basis for evaluation programs users of the data",
        ],
    ),
    "uses_to_avoid": (
        "Uses to avoid",
        "Use",
        "What uses or interpretations does the documentation warn against or say the data is not suited for?",
        [
            "should not be used",
            "not intended caution when comparing",
            "not an inspection form rating purposes only",
        ],
    ),
    "related_datasets": (
        "Related datasets",
        "Use",
        "What related datasets, companion files or systems are mentioned, and how do they relate?",
        [
            "related data system auxiliary files",
            "Crash Report Sampling System",
            "part of larger database atlas",
            "bridge management system element data",
        ],
    ),
    "citation": (
        "Citation",
        "Use",
        "How should the dataset or its documentation be cited or credited?",
        ["suggested citation format", "acknowledgment credit", "report number date title"],
    ),
}
