# Results

Headline numbers for the concept paper. `uv run python -m pipeline` rewrites this file, so edit `pipeline/templates/results.md` instead.

Live site: https://highway-data-commons.pages.dev

Prototype built by KANEA LLC, December 2026. Public data only. Not an official FHWA or NHTSA product.

| Result | Value | Computed by | Source file |
|---|---|---|---|
| Datasets documented | {{ sheets|length }} | `pipeline/draft.py` | `datasheets/drafts/` |
| Datasheet fields drafted by AI | {{ total.fields }} | `pipeline/draft.py` | `datasheets/drafts/` |
| Fields reviewed by a person so far | {{ total.reviewed }} of {{ total.fields }} | `pipeline/accuracy.py` | `datasheets/verified/` |
{% if done %}
| Fields correct as drafted | {{ total.correct_as_drafted }} of {{ total.fields }} ({{ total.percent_correct_as_drafted }}%) | `pipeline/accuracy.py` | `datasheets/verified/` |
{% endif %}
| AI quotes found in the passage they cite | {{ quotes.ok }} of {{ quotes.total }} | `pipeline/draft.py` | `datasheets/drafts/` |
| Georgia records profiled | {{ nbi.records }}; {{ fars.records }} | `pipeline/profile.py` | `data/processed/profile_*.json` |
| Fatal crashes linked to a bridge | {{ link.linked }} of {{ "{:,}".format(link.crashes_mapped) }} ({{ link.linked_pct }}%), within {{ link.rule_meters }} meters | `pipeline/link.py` | `data/processed/linkage.json` |
| Linked, rural | {{ link.by_area.Rural.linked }} of {{ link.by_area.Rural.of }} ({{ link.by_area.Rural.pct }}%) | `pipeline/link.py` | `data/processed/linkage.json` |
| Linked, urban | {{ link.by_area.Urban.linked }} of {{ link.by_area.Urban.of }} ({{ link.by_area.Urban.pct }}%) | `pipeline/link.py` | `data/processed/linkage.json` |

## Main findings

{% for f in findings %}
- {{ f.text|safe }}
{% endfor %}

## Use with care

{% if not done %}
- The review is not finished, so there is no accuracy figure yet. Use "{{ total.reviewed }} of {{ total.fields }} fields reviewed so far", with the date.
{% endif %}
- The quote check shows that a quote exists in the source. It does not show that the answer is right.
- "Near a bridge" does not mean the bridge played a part in the crash.
- We did not measure time saved and make no claim about it.

## Screenshots

Taken from the live site. Retake them if the numbers above change.

- [Home page](results/home.png)
- [Linkage map](results/linkage_map.png)
