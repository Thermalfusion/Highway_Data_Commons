"""Split the source documentation into passages for search and citation.

Passages never cross a page break, so a citation always maps to one page. Web records have no
pages and are split by section.
"""

import json
import logging
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pypdf

DOCS = Path(__file__).resolve().parent.parent / "data/docs"
MAX_CHARS = 1800
OVERLAP = 200
HEADING = re.compile(
    r"^(Items? \d+[A-Z]?(?: (?:through|and) (?:Item )?\d+)? ?[-–] ?.+|Condition Ratings.*"
    r"|Appraisal Ratings.*)$",
    re.MULTILINE,
)
logging.getLogger("pypdf").setLevel(logging.ERROR)


def _clean(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n", text).strip()


def _split(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    parts, start = [], 0
    while start < len(text):
        end = min(start + MAX_CHARS, len(text))
        if end < len(text):
            end = max(text.rfind("\n", start + MAX_CHARS // 2, end), start + MAX_CHARS // 2)
        parts.append(text[start:end])
        if end == len(text):
            break
        start = end - OVERLAP
    return parts


def coding_guide() -> list[dict]:
    """FHWA Coding Guide. The printed page number is the last line of most pages."""
    out, section = [], "Front matter"
    for i, page in enumerate(pypdf.PdfReader(DOCS / "mtguide.pdf").pages, 1):
        text = _clean(page.extract_text() or "")
        if len(text) < 30:
            continue
        last = text.splitlines()[-1].strip()
        second = text.splitlines()[-2].strip() if text.count("\n") else ""
        printed = next((x for x in (last, second) if re.fullmatch(r"[ivx]+|\d{1,2}|[A-E]-?\d+", x)), None)
        if m := re.match(r"\s*(INTRODUCTION|DEFINITION OF TERMS|TABLE OF CONTENTS|APPENDIX [A-E])", text):
            section = m.group(1).title()
        # split at item headings so each passage carries its own item number
        starts = [m.start() for m in HEADING.finditer(text)]
        for a, b in zip([0, *starts], [*starts, len(text)]):
            piece = text[a:b].strip()
            if m := HEADING.match(piece):
                section = re.sub(r"\s*\(cont.?d\)", "", m.group(0)).strip()
                section = re.sub(r" \d+ digits?$", "", section)
            if len(piece) < 60:
                continue
            for part in _split(piece):
                out.append(
                    {
                        "document": "FHWA Recording and Coding Guide, FHWA-PD-96-001 (1995)",
                        "file": "mtguide.pdf",
                        "pdf_page": i,
                        "printed_page": printed,
                        "section": section,
                        "text": part,
                    }
                )
    return out


def fars_manual() -> list[dict]:
    """FARS manual. Each page opens with its section name and printed page number."""
    out = []
    for i, page in enumerate(pypdf.PdfReader(DOCS / "FARS_Manual_813794.pdf").pages, 1):
        text = _clean(page.extract_text() or "")
        if len(text) < 30:
            continue
        lines = [x.strip() for x in text.splitlines()[:3]]
        printed = next((x for x in lines if re.fullmatch(r"[ivx]+|\d{1,3}|[A-H]-\d+", x)), None)
        section = next((x for x in lines if x != printed and "1975-2024" not in x), "Front matter")
        for part in _split(text):
            out.append(
                {
                    "document": "FARS Analytical User's Manual, 1975-2024, DOT HS 813 794 (2026)",
                    "file": "FARS_Manual_813794.pdf",
                    "pdf_page": i,
                    "printed_page": printed,
                    "section": section[:90],
                    "text": part,
                }
            )
    return out


def _record(document: str, file: str, section: str, text: str) -> dict:
    return {
        "document": document,
        "file": file,
        "pdf_page": None,
        "printed_page": None,
        "section": section,
        "text": text,
    }


def fars_release_notes() -> list[dict]:
    text = _clean((DOCS / "FARS2023_Release_Notes.txt").read_text(encoding="utf-8", errors="replace"))
    return [_record("FARS 2023 Release Notes", "FARS2023_Release_Notes.txt", "Whole file", text)]


def fars_catalog_record() -> list[dict]:
    """The FARS records in DOT's catalog: the parent record and the raw data download record."""
    out = []
    for d in json.loads((DOCS / "DOT_catalog.json").read_text())["dataset"]:
        if d.get("identifier") in ("DOT-25", "25.3"):
            lines = [f"{k}: {v if isinstance(v, str) else json.dumps(v)}" for k, v in d.items()]
            out += [
                _record("U.S. DOT data catalog", "DOT_catalog.json", f"Record {d['identifier']}", t)
                for t in _split("\n".join(lines))
            ]
    return out


def ntad_metadata() -> list[dict]:
    """NTAD metadata record for the NBI, one passage per section."""
    names = {
        "idAbs": "Abstract",
        "idCitation": "Citation",
        "dataExt": "Extent",
        "idPoC": "Point of contact",
        "idPurp": "Purpose",
        "idCredit": "Credit",
        "resConst": "Use constraints",
        "aggrInfo": "Larger work",
        "rpCntInfo": "Metadata contact",
        "dataLineage": "Lineage",
        "report": "Data quality report",
        "distributor": "Distribution",
        "overview": "Attribute overview",
        "VectSpatRep": "Record count",
    }
    skip = {"searchKeys", "themeKeys", "placeKeys", "envirDesc", "ArcGISFormat", "ArcGISProfile", "CreaDate"}
    out = []
    for top in ET.parse(DOCS / "NTAD_NBI_metadata.xml").getroot():
        for el in top:
            if el.tag in skip:
                continue
            lines = []
            for leaf in el.iter():
                value = re.sub(r"<[^>]+>", " ", leaf.text or "")
                value = re.sub(r"\s+", " ", value).strip()
                if value and not len(leaf):
                    lines.append(f"{leaf.tag}: {value}")
            if lines:
                section = names.get(el.tag, el.tag)
                out += [
                    _record(
                        "NTAD metadata record, National Bridge Inventory", "NTAD_NBI_metadata.xml", section, t
                    )
                    for t in _split("\n".join(lines))
                ]
    return out


SOURCES = {
    "nbi": (coding_guide, ntad_metadata),
    "fars": (fars_manual, fars_release_notes, fars_catalog_record),
}


def passages(dataset: str) -> list[dict]:
    out, seen = [], set()
    for load in SOURCES[dataset]:
        for p in load():
            key = (p["file"], p["pdf_page"], p["section"], p["text"])
            if key not in seen:
                seen.add(key)
                out.append(p)
    return [{"id": i, **p} for i, p in enumerate(out)]
