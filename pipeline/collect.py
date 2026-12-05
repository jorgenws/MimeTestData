#!/usr/bin/env python3
"""Run every available detector over the whole corpus and record raw +
normalized results to results/detections.jsonl.

Each detector is an adapter in ../detectors that prints JSONL keyed by path.
A detector that isn't installed simply produces no rows and is skipped.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from common import DETECTIONS, MANIFEST, ROOT, read_jsonl, rel, write_jsonl
from normalize import normalize

DETECTORS = ROOT / "detectors"
PY = sys.executable  # the venv python running this script

# tool name -> command to run the adapter (file paths appended per batch).
# Every detector here is a distinct implementation and votes equally. To test a
# detector against this corpus, remove it from this list (if present) and
# recompute, so the labels don't depend on the tool being tested.
ADAPTERS: list[tuple[str, list[str]]] = [
    ("file",          [PY, str(DETECTORS / "detect_file.py")]),
    ("puremagic",     [PY, str(DETECTORS / "detect_puremagic.py")]),
    ("filetype",      [PY, str(DETECTORS / "detect_filetype.py")]),
    ("filetype-node", ["node", str(DETECTORS / "detect_filetype_node.mjs")]),
    ("tika",          [PY, str(DETECTORS / "detect_tika.py")]),
    ("exiftool",      [PY, str(DETECTORS / "detect_exiftool.py")]),
    ("siegfried",     [PY, str(DETECTORS / "detect_siegfried.py")]),
    # mimespy is the tool UNDER TEST, run as two voters (its spy + investigate
    # methods). Collected here so they can be scored, but kept out of their own
    # ground truth -- and since mimespy identifies via PRONOM like siegfried,
    # exclude that voter too:
    #   vote --exclude mimespy-spy mimespy-investigate siegfried
    # Built into the image (not run from source); skipped if the build was.
    ("mimespy-spy",         ["dotnet", "/opt/mimespy-bin/mimespy-adapter.dll", "spy"]),
    ("mimespy-investigate", ["dotnet", "/opt/mimespy-bin/mimespy-adapter.dll", "investigate"]),
]

BATCH = 400


def batches(items: list, n: int):
    for i in range(0, len(items), n):
        yield items[i:i + n]


def main() -> int:
    manifest = read_jsonl(MANIFEST)
    if not manifest:
        print("manifest is empty; run fetch first", file=sys.stderr)
        return 1

    abspaths = [str((ROOT / r["file"]).resolve()) for r in manifest]
    id_by_path = {p: r["id"] for p, r in zip(abspaths, manifest)}
    print(f"corpus: {len(abspaths)} files")

    rows: list[dict] = []
    for tool, base_cmd in ADAPTERS:
        n = 0
        for chunk in batches(abspaths, BATCH):
            try:
                proc = subprocess.run(base_cmd + chunk, capture_output=True, text=True)
            except FileNotFoundError:
                print(f"[{tool}] runtime missing; skipped")
                break
            if proc.returncode != 0 and not proc.stdout.strip():
                print(f"[{tool}] not available / errored; skipped ({proc.stderr.strip()[:120]})")
                break
            for line in proc.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                d = json.loads(line)
                raw_mime = d.get("mime")
                norm = normalize(raw_mime)
                rows.append({
                    "id": id_by_path.get(d["path"]),
                    "file": rel(Path(d["path"])),
                    "tool": tool,
                    "mime_raw": raw_mime,
                    "mime": norm,
                    "abstain": norm is None,
                    "error": d.get("error"),
                })
                n += 1
        if n:
            print(f"[{tool}] {n} detections")

    # Adapters (esp. the Tika server and siegfried) emit rows in arbitrary
    # order, so sort to a stable key before writing -- same detections, same
    # bytes every run, so the committed file only churns on real changes.
    rows.sort(key=lambda r: (r["id"] or "", r["tool"]))
    write_jsonl(DETECTIONS, rows)
    print(f"detections: {len(rows)} rows -> {rel(DETECTIONS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
