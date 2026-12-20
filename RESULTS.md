# Results

Headline numbers for the concept paper. `uv run python -m pipeline` rewrites this file, so edit `pipeline/templates/results.md` instead.

Live site: https://highway-data-commons.pages.dev

Prototype built by KANEA LLC, December 2026. Public data only. Not an official FHWA or NHTSA product.

| Result | Value | Computed by | Source file |
|---|---|---|---|
| Datasets documented | 2 | `pipeline/draft.py` | `datasheets/drafts/` |
| Datasheet fields drafted by AI | 46 | `pipeline/draft.py` | `datasheets/drafts/` |
| Fields reviewed by a person so far | 7 of 46 | `pipeline/accuracy.py` | `datasheets/verified/` |
| AI quotes found in the passage they cite | 180 of 186 | `pipeline/draft.py` | `datasheets/drafts/` |
| Georgia records profiled | 15,090 bridges: 10,115 rural and 4,975 urban; 1,486 fatal crashes: 509 rural and 977 urban | `pipeline/profile.py` | `data/processed/profile_*.json` |
| Fatal crashes linked to a bridge | 113 of 1,485 (7.6%), within 100 meters | `pipeline/link.py` | `data/processed/linkage.json` |
| Linked, rural | 19 of 509 (3.7%) | `pipeline/link.py` | `data/processed/linkage.json` |
| Linked, urban | 94 of 976 (9.6%) | `pipeline/link.py` | `data/processed/linkage.json` |

## Main findings

- 64.2% of Georgia bridges over water, not counting culverts, have no scour evaluation (erosion at the foundations) on record.
- Travel speed is not known for 94.4% of vehicles in Georgia's fatal crashes, against 60.2% in the rest of the country.
- Our 100-meter rule links only 6 of 12 crashes known to have struck a bridge, so simple location matching needs testing before anyone relies on it.

## Use with care

- The review is not finished, so there is no accuracy figure yet. Use "7 of 46 fields reviewed so far", with the date.
- The quote check shows that a quote exists in the source. It does not show that the answer is right.
- "Near a bridge" does not mean the bridge played a part in the crash.
- We did not measure time saved and make no claim about it.

## Screenshots

Taken from the live site. Retake them if the numbers above change.

- [Home page](results/home.png)
- [Linkage map](results/linkage_map.png)
