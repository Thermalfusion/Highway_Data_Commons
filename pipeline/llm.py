"""Model backends for drafting. Set LLM_BACKEND to ollama (default) or anthropic."""

import json
import os

import requests
from dotenv import load_dotenv

load_dotenv()
BACKEND = os.getenv("LLM_BACKEND", "ollama")
OLLAMA = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma4:26b")
EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5")
CONTEXT_TOKENS = 32768


def _ollama_post(path: str, body: dict) -> dict:
    r = requests.post(OLLAMA + path, json=body, timeout=900)
    r.raise_for_status()
    return r.json()


def ask(system: str, user: str, schema: dict) -> dict:
    """Schema-constrained JSON answer. Raises if the reply was cut off or refused."""
    if BACKEND == "ollama":
        d = _ollama_post(
            "/api/chat",
            {
                "model": OLLAMA_MODEL,
                "stream": False,
                "think": False,
                "format": schema,
                "options": {"temperature": 0, "seed": 1, "num_ctx": CONTEXT_TOKENS, "num_predict": 3000},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            },
        )
        if d.get("done_reason") != "stop":
            raise RuntimeError(f"answer not complete: {d.get('done_reason')}")
        return json.loads(d["message"]["content"])
    if BACKEND == "anthropic":
        import anthropic

        r = anthropic.Anthropic().messages.create(
            model=ANTHROPIC_MODEL,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
        )
        if r.stop_reason != "end_turn":
            raise RuntimeError(f"answer not complete: {r.stop_reason}")
        return json.loads(next(b.text for b in r.content if b.type == "text"))
    raise ValueError(f"unknown LLM_BACKEND: {BACKEND}")


def embed(texts: list[str]) -> list[list[float]]:
    out = []
    for i in range(0, len(texts), 32):
        out += _ollama_post(
            "/api/embed", {"model": EMBED_MODEL, "truncate": True, "input": texts[i : i + 32]}
        )["embeddings"]
    return out


def model_record() -> dict:
    if BACKEND == "anthropic":
        return {"backend": "anthropic", "model": ANTHROPIC_MODEL}
    tags = {m["name"]: m for m in requests.get(OLLAMA + "/api/tags", timeout=30).json()["models"]}
    m = tags[OLLAMA_MODEL]
    return {
        "backend": "ollama",
        "ollama_version": requests.get(OLLAMA + "/api/version", timeout=30).json()["version"],
        "model": OLLAMA_MODEL,
        "digest": m["digest"],
        "parameters": m["details"]["parameter_size"],
        "quantization": m["details"]["quantization_level"],
        "temperature": 0,
        "seed": 1,
    }
