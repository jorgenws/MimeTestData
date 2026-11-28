"""Shared paths and small helpers for the MimeTestData pipeline."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable, Iterator

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "corpus"
SOURCED = CORPUS / "sourced"
MANIFEST = ROOT / "manifest" / "corpus.jsonl"
RESULTS = ROOT / "results"
DETECTIONS = RESULTS / "detections.jsonl"
CONSENSUS = RESULTS / "consensus.jsonl"
REPORT = RESULTS / "report.md"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def iter_corpus_files() -> Iterator[Path]:
    """Every real sample file currently in the corpus, in stable order."""
    if not SOURCED.exists():
        return
    yield from sorted(p for p in SOURCED.rglob("*") if p.is_file())


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))
