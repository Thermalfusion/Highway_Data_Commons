"""Count how many drafted fields the reviewer accepted unchanged.

Agreed "not found in source" answers count as correct and are also reported separately.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERIFIED = ROOT / "datasheets/verified"


def tally(fields: list[dict]) -> dict:
    done = [f for f in fields if f["status"]]
    ok = [f for f in done if f["status"] == "correct as drafted"]
    return {
        "fields": len(fields),
        "reviewed": len(done),
        "correct_as_drafted": len(ok),
        "of_which_agreed_not_in_source": sum(not f["ai_found"] for f in ok),
        "corrected": sum(f["status"] == "corrected" for f in done),
        "added_by_reviewer": sum(f["status"] == "added by reviewer" for f in done),
        "percent_correct_as_drafted": round(100 * len(ok) / len(done)) if done else None,
    }


def first_pass() -> dict:
    """Score when every field first had a decision, and how many fields were revisited after that."""
    log = []
    for ds in ("nbi", "fars"):
        lines = (VERIFIED / f"{ds}_log.jsonl").read_text().splitlines()
        log += [{**json.loads(line), "dataset": ds} for line in lines]
    log.sort(key=lambda e: e["time"])
    total = sum(len(json.loads((VERIFIED / f"{ds}.json").read_text())["fields"]) for ds in ("nbi", "fars"))
    status, score, later = {}, None, set()
    for e in log:
        key = (e["dataset"], e["field"])
        status[key] = e["status"]
        if score is not None:
            later.add(key)
        elif len(status) == total and all(status.values()):
            score = list(status.values()).count("correct as drafted")
    return {"correct_as_drafted": score, "revisited": len(later)}


def main() -> None:
    reviews = {
        p.stem: json.loads(p.read_text())["fields"]
        for p in sorted(VERIFIED.glob("*.json"))
        if p.stem in ("nbi", "fars")
    }
    out = {k: tally(v) for k, v in reviews.items()}
    out["all"] = tally([f for v in reviews.values() for f in v])
    out["first_pass"] = first_pass()
    (ROOT / "data/processed/accuracy.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
