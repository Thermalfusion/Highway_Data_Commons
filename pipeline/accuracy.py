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


def main() -> None:
    reviews = {
        p.stem: json.loads(p.read_text())["fields"]
        for p in sorted(VERIFIED.glob("*.json"))
        if p.stem in ("nbi", "fars")
    }
    out = {k: tally(v) for k, v in reviews.items()}
    out["all"] = tally([f for v in reviews.values() for f in v])
    (ROOT / "data/processed/accuracy.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
