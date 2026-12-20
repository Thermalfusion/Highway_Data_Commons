"""Draft a datasheet: retrieve passages for each field, query the model, check its quotes.

Usage: uv run python -m pipeline.draft {nbi,fars}

Quotes that do not appear in the cited passage are flagged, never fixed.
"""

import argparse
import hashlib
import json
import math
import re
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import jsonschema
import numpy as np

from pipeline import llm
from pipeline.documents import passages
from pipeline.fields import DATASETS, FIELDS

ROOT = Path(__file__).resolve().parent.parent
PROMPT = ROOT / "pipeline/prompts/draft_field.md"
OUT = ROOT / "datasheets/drafts"
MANUAL_CHARS = 16000  # how much of the PDF manual the model is shown per field
NOT_FOUND = "not found in source"


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class Search:
    """BM25 and embedding search, merged by reciprocal rank."""

    def __init__(self, items: list[dict]):
        self.items = items
        texts = [f"{p['section']}\n{p['text']}" for p in items]
        self.counts = [Counter(words(t)) for t in texts]
        self.lengths = np.array([sum(c.values()) for c in self.counts])
        self.df = Counter(w for c in self.counts for w in c)
        self.vectors = np.array(llm.embed(["search_document: " + t for t in texts]))

    def bm25(self, query: str) -> np.ndarray:
        n, mean = len(self.items), self.lengths.mean()
        score = np.zeros(n)
        for w in set(words(query)):
            if w in self.df:
                idf = math.log(1 + (n - self.df[w] + 0.5) / (self.df[w] + 0.5))
                tf = np.array([c[w] for c in self.counts])
                score += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * self.lengths / mean))
        return score

    def top(self, queries: list[str]) -> list[dict]:
        fused = np.zeros(len(self.items))
        for q, v in zip(queries, np.array(llm.embed(["search_query: " + q for q in queries]))):
            for score in (self.bm25(q), self.vectors @ v):
                rank = np.empty(len(score))
                rank[np.argsort(-score)] = np.arange(len(score))
                fused += 1 / (20 + rank)
        order = [self.items[i] for i in np.argsort(-fused)]
        manual, size = [], 0
        for p in order:
            if p["pdf_page"] and "ontents" not in p["section"] and size < MANUAL_CHARS:
                manual.append(p)
                size += len(p["text"])
        records = [p for p in self.items if not p["pdf_page"]]  # only a handful
        return records + manual


def answer_schema(ids: list[int]) -> dict:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["found", "value", "citations"],
        "properties": {
            "found": {"type": "boolean"},
            "value": {"type": "string"},
            "citations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["passage", "quote"],
                    "properties": {"passage": {"type": "integer", "enum": ids}, "quote": {"type": "string"}},
                },
            },
        },
    }


def where(p: dict) -> str:
    if not p["pdf_page"]:
        return f'{p["document"]}, section "{p["section"]}"'
    page = f"page {p['printed_page']}" if p["printed_page"] else f"PDF page {p['pdf_page']}"
    return f'{p["document"]}, {page}, section "{p["section"]}"'


def check_quote(quote: str, p: dict, shown: list[dict]) -> str:
    """Ignores punctuation and line breaks, which PDF extraction mangles."""

    def squash(t):
        return "".join(words(t))

    q = squash(quote)
    if len(q) < 4:
        return "too short to check"
    if q in squash(p["text"]):
        return "found in cited passage"
    if any(q in squash(o["text"]) for o in shown):
        return "found in a different passage"
    return "not found"


def draft_field(dataset: dict, key: str, search: Search, system: str) -> dict:
    label, group, question, queries = FIELDS[key]
    shown = search.top([question, *queries])
    numbered = dict(enumerate(shown, 1))
    body = "\n\n".join(f"[Passage {n}] {where(p)}\n{p['text']}" for n, p in numbered.items())
    user = (
        f"Dataset: {dataset['name']}\n{dataset['context']}\n\nField: {label}\n"
        f"Question: {question}\n\nPassages:\n\n{body}\n\n"
        f"Field: {label}\nQuestion: {question}\nAnswer as JSON."
    )
    schema = answer_schema(list(numbered))
    start = time.time()
    a = llm.ask(system, user, schema)
    jsonschema.validate(a, schema)
    found = a["found"] and a["value"].strip().lower() != NOT_FOUND
    citations = []
    for c in a["citations"] if found else []:
        p = numbered[c["passage"]]
        citations.append(
            {k: p[k] for k in ("document", "file", "pdf_page", "printed_page", "section")}
            | {"quote": c["quote"], "quote_check": check_quote(c["quote"], p, shown)}
        )
    return {
        "field": key,
        "label": label,
        "group": group,
        "question": question,
        "found": found,
        "value": a["value"].strip() if found else NOT_FOUND,
        "citations": citations,
        "seconds": round(time.time() - start, 1),
        "passages_shown": [p["id"] for p in shown],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=DATASETS)
    ap.add_argument("--fields", nargs="*", default=list(FIELDS), help="draft only these, print, do not save")
    args = ap.parse_args()
    if args.fields == list(FIELDS) and (ROOT / f"datasheets/verified/{args.dataset}.json").exists():
        ap.error("this dataset already has a human review; a new draft would make it meaningless")
    system = PROMPT.read_text()
    search = Search(passages(args.dataset))
    results = []
    for key in args.fields:
        r = draft_field(DATASETS[args.dataset], key, search, system)
        results.append(r)
        print(f"\n## {r['label']}  [{r['seconds']} s]\n{r['value']}")
        for c in r["citations"]:
            print(
                f"   - p.{c['printed_page'] or c['pdf_page']} {c['section'][:50]} | {c['quote_check']} | {c['quote'][:140]}"
            )
    if args.fields != list(FIELDS):
        return
    out = {
        "dataset": args.dataset,
        "name": DATASETS[args.dataset]["name"],
        "context": DATASETS[args.dataset]["context"],
        "drafted_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": llm.model_record(),
        "embedding_model": llm.EMBED_MODEL,
        "prompt_file": str(PROMPT.relative_to(ROOT)),
        "prompt_sha256": hashlib.sha256(system.encode()).hexdigest(),
        "prompt": system,
        "fields": results,
    }
    (OUT / f"{args.dataset}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"\nsaved {len(results)} fields")


if __name__ == "__main__":
    main()
