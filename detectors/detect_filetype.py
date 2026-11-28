#!/usr/bin/env python3
"""Detector adapter: filetype (independent pure-Python, header-signature based).

filetype only knows a fixed set of binary formats and abstains (returns None)
on everything else (text, many documents) -- that abstention is expected and
handled downstream.
"""
import json
import sys

import filetype

TOOL = "filetype"


def detect(path: str) -> dict:
    try:
        kind = filetype.guess(path)
    except Exception as e:
        return {"path": path, "tool": TOOL, "mime": None, "raw": None, "error": str(e)}
    if kind is None:
        return {"path": path, "tool": TOOL, "mime": None, "raw": None}
    return {"path": path, "tool": TOOL, "mime": kind.mime, "raw": f"{kind.mime} ext={kind.extension}"}


def main(paths: list[str]) -> int:
    for p in paths:
        print(json.dumps(detect(p), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
