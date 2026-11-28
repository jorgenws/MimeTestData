#!/usr/bin/env python3
"""Detector adapter: puremagic (independent pure-Python implementation)."""
import json
import sys

import puremagic

TOOL = "puremagic"


def detect(path: str) -> dict:
    try:
        matches = puremagic.magic_file(path)
    except Exception as e:  # puremagic raises on files it can't read/match
        return {"path": path, "tool": TOOL, "mime": None, "raw": None, "error": str(e)}
    if not matches:
        return {"path": path, "tool": TOOL, "mime": None, "raw": None}
    best = matches[0]
    mime = (getattr(best, "mime_type", "") or "").strip() or None
    raw = f"{mime or ''} ext={getattr(best, 'extension', '')} conf={getattr(best, 'confidence', '')}"
    return {"path": path, "tool": TOOL, "mime": mime, "raw": raw}


def main(paths: list[str]) -> int:
    for p in paths:
        print(json.dumps(detect(p), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
