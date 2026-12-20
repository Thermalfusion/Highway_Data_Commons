"""Review tool: shows each AI draft next to the page it cites and records the decision.

Usage: uv run python -m verify.server, then open http://127.0.0.1:8765

Decisions go to datasheets/verified/<dataset>.json and are appended to <dataset>_log.jsonl.
"""

import hashlib
import json
import os
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs, urlparse

from pipeline.documents import DOCS, passages
from pipeline.fields import DATASETS

ROOT = Path(__file__).resolve().parent.parent
DRAFTS, VERIFIED = ROOT / "datasheets/drafts", ROOT / "datasheets/verified"
PORT = 8765
REVIEWER = os.getenv("REVIEWER", "David Prempeh, KANEA LLC")
GUIDE = Path(__file__).parent / "guide/Check_the_Source.pdf"
PDFS = {"mtguide.pdf", "FARS_Manual_813794.pdf"}
STATUSES = {"correct as drafted", "corrected", "added by reviewer"}
NOT_FOUND = "not found in source"
PASSAGES: dict[str, list[dict]] = {}
LOCK = Lock()


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def load(dataset: str) -> dict:
    """Saved review, or a blank one built from the draft."""
    raw = (DRAFTS / f"{dataset}.json").read_bytes()
    path, digest = VERIFIED / f"{dataset}.json", hashlib.sha256(raw).hexdigest()
    if path.exists():
        review = json.loads(path.read_text())
        if review["draft_sha256"] != digest:
            raise RuntimeError(f"the {dataset} draft changed after its review started")
        return review
    draft = json.loads(raw)
    return {
        "dataset": dataset,
        "name": draft["name"],
        "context": draft["context"],
        "drafted_at": draft["drafted_at"],
        "model": draft["model"],
        "prompt_file": draft["prompt_file"],
        "prompt_sha256": draft["prompt_sha256"],
        "draft_sha256": digest,
        "reviewer": REVIEWER,
        "fields": [
            {
                **{k: f[k] for k in ("field", "label", "group", "question")},
                "ai_found": f["found"],
                "ai_draft": f["value"],
                "ai_citations": f["citations"],
                "status": None,
                "verified_value": None,
                "reviewer_source": None,
                "note": None,
                "verified_at": None,
            }
            for f in draft["fields"]
        ],
    }


def save(dataset: str, body: dict) -> dict:
    with LOCK:
        review = load(dataset)
        field = next(f for f in review["fields"] if f["field"] == body["field"])
        value = str(body.get("value", "")).strip()
        source = str(body.get("source") or "").strip() or None
        if body["action"] == "accept":
            status, value = "correct as drafted", field["ai_draft"]
        elif body["action"] == "edit":
            if not value:
                raise ValueError("The value is empty.")
            if value == field["ai_draft"] and not source:
                raise ValueError(
                    "The text is the same as the draft. Use 'Correct as drafted', or, if the "
                    "citation is wrong, enter the right source."
                )
            if not field["ai_citations"] and not source:
                raise ValueError("The AI cited nothing for this field, so please enter your source.")
            status = "corrected" if field["ai_found"] else "added by reviewer"
        elif body["action"] == "reset":
            status = value = None
        else:
            raise ValueError("unknown action")
        assert status is None or status in STATUSES
        before = {k: field[k] for k in ("status", "verified_value")}
        note = str(body.get("note") or "").strip() or None
        field.update(
            status=status,
            verified_value=value,
            reviewer_source=source if status else None,
            note=note if status else None,
            verified_at=now() if status else None,
        )
        VERIFIED.mkdir(exist_ok=True)
        tmp = VERIFIED / f"{dataset}.json.tmp"
        tmp.write_text(json.dumps(review, indent=2, ensure_ascii=False) + "\n")
        tmp.replace(VERIFIED / f"{dataset}.json")
        with (VERIFIED / f"{dataset}_log.jsonl").open("a") as log:
            log.write(
                json.dumps(
                    {
                        "time": now(),
                        "reviewer": REVIEWER,
                        "field": field["field"],
                        "action": body["action"],
                        "status": status,
                        "before": before,
                        "ai_draft": field["ai_draft"],
                        "verified_value": value,
                        "source": source,
                        "note": note,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
        return review


def source_text(dataset: str, file: str, page: str, section: str) -> str:
    """Full text of the cited page, or of the section for web records."""
    if dataset not in PASSAGES:
        PASSAGES[dataset] = passages(dataset)
    hits = [
        p["text"]
        for p in PASSAGES[dataset]
        if p["file"] == file and (str(p["pdf_page"]) == page if page else p["section"] == section)
    ]
    return "\n\n".join(hits)


class Handler(BaseHTTPRequestHandler):
    def send(self, code: int, body: bytes, kind: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def json(self, code: int, data) -> None:
        self.send(code, json.dumps(data).encode(), "application/json")

    def local(self) -> bool:
        """Block cross-site requests and DNS rebinding."""
        hosts = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
        origin = self.headers.get("Origin")
        ok = self.headers.get("Host") in hosts and (not origin or urlparse(origin).netloc in hosts)
        if not ok:
            self.json(403, {"error": "local use only"})
        return ok

    def do_GET(self) -> None:
        if not self.local():
            return
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/":
                self.send(
                    200, (Path(__file__).parent / "index.html").read_bytes(), "text/html; charset=utf-8"
                )
            elif url.path == "/guide.pdf":
                self.send(200, GUIDE.read_bytes(), "application/pdf")
            elif url.path == "/api/review" and q.get("dataset") in DATASETS:
                self.json(200, load(q["dataset"]))
            elif url.path == "/api/source" and q.get("dataset") in DATASETS:
                self.json(
                    200,
                    {
                        "text": source_text(
                            q["dataset"], q.get("file", ""), q.get("page", ""), q.get("section", "")
                        )
                    },
                )
            elif url.path.startswith("/docs/") and url.path[6:] in PDFS:
                self.send(200, (DOCS / url.path[6:]).read_bytes(), "application/pdf")
            else:
                self.json(404, {"error": "not found"})
        except (RuntimeError, FileNotFoundError) as e:
            self.json(409, {"error": str(e)})

    def do_POST(self) -> None:
        if not self.local():
            return
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path != "/api/save" or body.get("dataset") not in DATASETS:
                return self.json(404, {"error": "not found"})
            self.json(200, save(body["dataset"], body))
        except (ValueError, KeyError, StopIteration, RuntimeError) as e:
            self.json(400, {"error": str(e)})

    def log_message(self, *args) -> None:
        pass


if __name__ == "__main__":
    print(f"Open http://127.0.0.1:{PORT}   (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
