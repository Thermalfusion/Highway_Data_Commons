# Highway Data Commons (prototype)

> Prototype built by KANEA LLC, December 2026. Public data only. Not an official FHWA or NHTSA product.

**Live site:** https://highway-data-commons.pages.dev

## Purpose

This prototype tests three methods for making public highway datasets research-ready, using Georgia data:

1. **AI documentation with human verification.** A language model drafts a datasheet from the official documentation, citing the source for each field. A person then checks every field.
2. **Fit-for-purpose profile.** Shows where the data are complete and where they are not, for example on rural and urban roads.
3. **Linkage.** Links fatal crashes to nearby bridges by location, with the matching rule and its limits stated.

## Results

<!-- results: written by pipeline/build_site.py -->
- **AI documentation:** Human review in progress: 7 of 46 fields reviewed.
- **Linkage:** 113 of 1,485 mapped fatal crashes (7.6%) are within 100 meters of a highway bridge point.
- 64.2% of Georgia bridges over water, not counting culverts, have no scour evaluation (erosion at the foundations) on record.
- Travel speed is not known for 94.4% of vehicles in Georgia's fatal crashes, against 60.2% in the rest of the country.
- Our 100-meter rule links only 6 of 12 crashes known to have struck a bridge, so simple location matching needs testing before anyone relies on it.
<!-- end results -->

## Reproduce it

You need [uv](https://docs.astral.sh/uv/) and about 1 GB of disk space.

```sh
git clone https://github.com/Thermalfusion/Highway_Data_Commons.git && cd Highway_Data_Commons
uv sync
uv run python -m pipeline.download     # fetches what it can and lists files to download by hand
uv run python -m pipeline              # rebuilds every result and the site
python3 -m http.server -d site 8000    # then open http://127.0.0.1:8000
```

Two sites block scripts, so step 3 names the files you must download in a browser and where to put them. [`data/processed/sources.json`](data/processed/sources.json) lists the size and SHA-256 of each file we used.

The AI drafts and the human review are inputs, so step 4 does not redo them. To draft again, install [Ollama](https://ollama.com) with `gemma4:26b` and `nomic-embed-text`, then run `uv run python -m pipeline.draft nbi` or `fars`. To review, run `uv run python -m verify.server` and read the [reviewer's guide](verify/guide/Check_the_Source.pdf).

## Where things are

| Folder | Contents |
|---|---|
| `pipeline/` | Code that loads, profiles and links the data, drafts the datasheets and builds the site |
| `pipeline/prompts/` | The prompt given to the AI model |
| `datasheets/drafts/` | What the AI wrote, with its quotes, the model version and the prompt |
| `datasheets/verified/` | The reviewed datasheets and a log of every decision |
| `verify/` | The local review tool |
| `data/processed/` | Computed results behind every figure |
| `site/` | The finished static site |
| `RESULTS.md` | Headline numbers and the code that computes each one |

## Data sources

| Dataset | Year | Documentation |
|---|---|---|
| [National Bridge Inventory](https://ngda-transportation-geoplatform.hub.arcgis.com/datasets/usdot::national-bridge-inventory), Georgia (FHWA data, copy published by BTS) | 2025, as of June 20, 2025 | [Recording and Coding Guide, FHWA-PD-96-001](https://rosap.ntl.bts.gov/view/dot/38886) |
| [Fatality Analysis Reporting System](https://www.nhtsa.gov/file-downloads?p=nhtsa/downloads/FARS/), Georgia records (NHTSA) | 2023 Final File | [Analytical User's Manual, 1975-2024](https://crashstats.nhtsa.dot.gov/Api/Public/ViewPublication/813794) |

## Known data discrepancies

We found these while loading the data. We report them as found and have not changed any source values. The counts come from [`data/processed/nbi_checks.json`](data/processed/nbi_checks.json) and [`data/processed/fars_checks.json`](data/processed/fars_checks.json), which the pipeline writes.

### Bridge locations: two sets of coordinates that do not always agree

The bridge file gives each location twice: as latitude and longitude in the Coding Guide format (Items 16 and 17), and as decimal columns (`LATDD`, `LONGDD`) that are not in FHWA's published record format. For Georgia's 15,090 bridges:

| Distance between the two locations | Bridges |
|---|---|
| More than 100 m | 1,910 |
| More than 1 km | 568 |
| More than 5 km | 108 |

All 15,090 bridges pass a simple "is it in Georgia?" range check on both sets, so that check does not reveal the problem. We compared both sets with Census county boundaries instead. Among the 568 bridges where the two differ by more than 1 km, 41 decimal locations fall more than 250 m outside the bridge's coded county. None of the Item 16 and 17 locations do.

We do not know what causes the difference.

### The rule we use for linkage

1. Use Items 16 and 17, not the decimal columns.
2. Flag a bridge if that location is more than 1 km outside its coded county. This flags 36 bridges.
3. Keep a flagged bridge if its county code belongs to the neighboring state named in Item 98A and the location matches that county. This keeps 26 bridges on the state line.
4. Leave out the other 10. Their locations are 1.4 to 92 km outside their coded county. Four are Army-owned and may be correct, but we could not confirm them.

That leaves 15,080 bridges for linkage. The result for every bridge is in [`data/processed/nbi_ga_2025_locations.csv`](data/processed/nbi_ga_2025_locations.csv), and the code is in [`pipeline/load_nbi.py`](pipeline/load_nbi.py).

**What this does not fix:** the county test only finds large errors. A location that is wrong but still inside the right county will pass. Each bridge is also a single point, so distances to long bridges are approximate.

### Bridge codes that are not in the 1995 Coding Guide

We checked 10 coded fields against the Guide. Six match fully. Four contain codes the Guide does not list for that field:

| Field | Bridges | Explanation |
|---|---|---|
| Item 63, operating rating method | 4,084 | Codes defined in FHWA's later [code mapping](https://www.fhwa.dot.gov/bridge/snbi/codemapping.cfm); most are `0`, engineering judgment |
| Item 31, design load | 520 | Same source; most are `A`, HL-93 |
| Item 22, owner | 11 | Same source; transit agency and Department of Veterans Affairs |
| Item 43B, main span design | 5 | Code `20`, "mixed types", which the Guide allows only for approach spans |

### Other points

- **Source of the bridge file.** FHWA's download site timed out from our network, so we used the copy published by the Bureau of Transportation Statistics. Its row counts match [FHWA's published 2025 counts](https://www.fhwa.dot.gov/bridge/nbi/ascii2025.cfm) for all 53 states and territories that submitted data (624,193 bridges in total; 15,090 in Georgia).
- **Undocumented columns.** We found no definition for the bridge columns `STATUS` and `DATE`, so we do not use them.
- **Crash locations.** One of Georgia's 1,486 fatal crashes in 2023 has no usable location and cannot be linked.

## Limitations

- Two datasets, one State and 46 fields make a small test. Results may differ elsewhere.
- One person, from the company that built the tool, does all the checking.
- The bridge and crash link uses one point per bridge. It misses some real cases, and "near a bridge" does not mean a bridge played a part in the crash.
- We did not measure time saved, so we claim none.

## License

Code: [Apache-2.0](LICENSE). The map uses [Leaflet](https://leafletjs.com) ([BSD-2-Clause](pipeline/vendor/leaflet/LICENSE)) and [OpenStreetMap](https://www.openstreetmap.org/copyright) background tiles. The source data belong to the agencies that publish them.

Built by KANEA LLC at private expense, December 2026.
