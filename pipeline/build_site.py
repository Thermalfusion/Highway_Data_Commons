"""Render the static site into site/ and refresh the results block in the README."""

import csv
import json
import re
import shutil
from itertools import groupby
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup, escape

from pipeline import dcat
from pipeline.accuracy import first_pass, tally
from verify.server import load

ROOT = Path(__file__).resolve().parent.parent
DATA, SITE, TEMPLATES = ROOT / "data/processed", ROOT / "site", ROOT / "pipeline/templates"
REPO = "https://github.com/Thermalfusion/Highway_Data_Commons"
REPO_PUBLIC = True
NAV = [
    ("index.html", "Home"),
    ("catalog.html", "Catalog"),
    ("linkage.html", "Linkage map"),
    ("method.html", "Method"),
    ("about.html", "About"),
]
HEADERS = """/*
  Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://tile.openstreetmap.org; base-uri 'none'; form-action 'none'; frame-ancestors 'none'
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
"""


def read(name: str):
    return json.loads((DATA / name).read_text())


def rich_inline(text: str) -> Markup:
    """Escape everything, then turn **bold** and http(s) addresses back into markup."""
    out = str(escape(text))
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"https?://[^\s<]*[^\s<.,;:)]", lambda m: f'<a href="{m[0]}">{m[0]}</a>', out)
    return Markup(out)


def rich(text: str) -> Markup:
    """Paragraphs and simple bullet lists."""
    html, items = [], []
    for line in [*text.splitlines(), ""]:
        bullet = re.match(r"\s*[*\-•]\s+(.*)", line)
        if bullet:
            items.append(f"<li>{rich_inline(bullet[1])}</li>")
            continue
        if items:
            html.append("<ul>" + "".join(items) + "</ul>")
            items = []
        if line.strip():
            html.append(f"<p>{rich_inline(line.strip())}</p>")
    return Markup("".join(html))


def findings(nbi: dict, fars: dict, link: dict) -> list[dict]:
    scour = next(f for f in nbi["fields"] if f["code"] == "Item 113")["all"]["text"]
    nation = next(c for c in fars["charts"] if c["id"] == "nation")["rows"]
    speed = next(r for r in nation if r["code"] == "TRAV_SP")["values"]
    at = next(x for x in link["by_distance"] if x["meters"] == link["rule_meters"])
    return [
        {
            "text": f"{scour} of Georgia bridges over water, not counting culverts, have no scour evaluation "
            "(erosion at the foundations) on record.",
            "href": "profile-nbi.html#scour-owner",
            "link": "Bridge profile",
        },
        {
            "text": f"Travel speed is not known for {speed[0]['text']} of vehicles in Georgia's fatal crashes, against "
            f"{speed[1]['text']} in the rest of the country.",
            "href": "profile-fars.html#nation",
            "link": "Crash profile",
        },
        {
            "text": f"Our {link['rule_meters']}-meter rule links only {at['struck_found']} of {link['struck_bridge']} crashes known to have "
            "struck a bridge, so simple location matching needs testing before anyone relies on it.",
            "href": "linkage.html",
            "link": "Linkage map",
        },
    ]


def write_readme_results(total: dict, done: bool, link: dict, found: list[dict]) -> None:
    review = (
        f"{total['correct_as_drafted']} of {total['fields']} fields correct as drafted, "
        f"{total['percent_correct_as_drafted']}%"
        if done
        else f"Human review in progress: {total['reviewed']} of {total['fields']} fields reviewed"
    )
    if done and total["of_which_agreed_not_in_source"]:
        review += (
            f" (including {total['of_which_agreed_not_in_source']} where the AI said the documentation "
            "has no answer and the reviewer agreed)"
        )
    lines = [
        f"- **AI documentation:** {review}.",
        f"- **Linkage:** {link['linked']} of {link['crashes_mapped']:,} mapped fatal crashes ({link['linked_pct']}%) are within "
        f"{link['rule_meters']} meters of a highway bridge point.",
        *[f"- {f['text']}" for f in found],
    ]
    path = ROOT / "README.md"
    head, rest = path.read_text().split("<!-- results: written by pipeline/build_site.py -->\n")
    path.write_text(
        head
        + "<!-- results: written by pipeline/build_site.py -->\n"
        + "\n".join(lines)
        + "\n<!-- end results -->"
        + rest.split("<!-- end results -->", 1)[1]
    )


def main() -> None:
    env = Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters.update(rich=rich, rich_inline=rich_inline)
    env.globals.update(nav=NAV, repo=REPO, repo_public=REPO_PUBLIC)
    (SITE / "data").mkdir(parents=True, exist_ok=True)

    def page(file: str, template: str, section: str | None = None, **context) -> None:
        (SITE / file).write_text(env.get_template(template).render(page=section or file, **context))

    sources, link = read("sources.json"), read("linkage.json")
    urls = {Path(k).name: v["source"] for k, v in sources.items()}
    profiles = {ds: read(f"profile_{ds}.json") for ds in dcat.META}
    reviews = {ds: load(ds) for ds in dcat.META}
    total = tally([f for r in reviews.values() for f in r["fields"]])
    done = total["reviewed"] == total["fields"]
    sheets = []
    for ds, m in dcat.META.items():
        review, t = reviews[ds], tally(reviews[ds]["fields"])
        s = {
            **m,
            "dataset": ds,
            "tally": t,
            "reviewer": review["reviewer"],
            "records": profiles[ds]["records"],
            "guide_url": sources[m["guide_file"]]["source"],
            "landing": dcat.LANDING[ds],
        }
        sheets.append(s)
        groups = [(g, list(fs)) for g, fs in groupby(review["fields"], key=lambda f: f["group"])]
        page(
            f"datasheet-{ds}.html",
            "datasheet.html",
            "catalog.html",
            s=s,
            groups=groups,
            urls=urls,
            model=review["model"],
        )
        page(f"profile-{ds}.html", "profile.html", "catalog.html", d=profiles[ds])
        (SITE / "data" / f"datasheet_{ds}.json").write_text(
            json.dumps(dcat.record(ds, review, t, sources), indent=2, ensure_ascii=False) + "\n"
        )
        shutil.copy(DATA / f"profile_{ds}.json", SITE / "data")

    found = findings(profiles["nbi"], profiles["fars"], link)
    page(
        "index.html",
        "home.html",
        sheets=sheets,
        total=total,
        done=done,
        link=link,
        findings=found,
    )
    page("catalog.html", "catalog.html", sheets=sheets)

    drafts = [json.loads((ROOT / f"datasheets/drafts/{ds}.json").read_text()) for ds in dcat.META]
    assert drafts[0]["model"] == drafts[1]["model"] and drafts[0]["prompt"] == drafts[1]["prompt"]
    checks = [c["quote_check"] for d in drafts for f in d["fields"] for c in f["citations"]]
    quotes = {"total": len(checks), "ok": checks.count("found in cited passage")}
    page(
        "method.html",
        "method.html",
        model=drafts[0]["model"],
        embed=drafts[0]["embedding_model"],
        prompt=drafts[0]["prompt"],
        per_sheet=len(drafts[0]["fields"]),
        total=total,
        done=done,
        first=first_pass(),
        link=link,
        quotes=quotes,
    )
    results = env.get_template("results.md").render(
        sheets=sheets, total=total, done=done, link=link, quotes=quotes, findings=found, **profiles
    )
    (ROOT / "RESULTS.md").write_text(results + "\n")
    page("about.html", "about.html")
    page("404.html", "404.html")

    at = next(x for x in link["by_distance"] if x["meters"] == link["rule_meters"])
    with (DATA / "linked_crashes_100m.csv").open(newline="") as f:
        links = [{**r, "is_culvert": r["is_culvert"] == "True"} for r in csv.DictReader(f)]
    page("linkage.html", "linkage.html", d=link, at=at, wide=link["by_distance"][-1], links=links)
    for name in ("linked_crashes_100m.csv", "map_data.js"):
        shutil.copy(DATA / name, SITE / "data")
    for name in ("style.css", "map.js"):
        shutil.copy(TEMPLATES / name, SITE)
    shutil.copytree(ROOT / "pipeline/vendor/leaflet", SITE / "leaflet", dirs_exist_ok=True)
    (SITE / "_headers").write_text(HEADERS)
    write_readme_results(total, done, link, found)
    print("built", ", ".join(sorted(p.name for p in SITE.glob("*.html"))))
    print(f"review: {total['reviewed']} of {total['fields']} fields")


if __name__ == "__main__":
    main()
