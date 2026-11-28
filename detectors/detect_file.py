#!/usr/bin/env python3
"""Detector adapter: GNU file / libmagic (C ecosystem).

Reads file paths on argv, prints one JSON object per line:
    {"path": ..., "tool": "file", "mime": "<raw mime or null>", "raw": "<raw>"}
`mime` is the tool's raw string; normalization/abstention is applied downstream.
"""
import json
import subprocess
import sys

TOOL = "file"


def detect(path: str) -> dict:
    try:
        out = subprocess.run(
            ["file", "--brief", "--mime-type", path],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
    except subprocess.CalledProcessError as e:
        return {"path": path, "tool": TOOL, "mime": None, "raw": None, "error": e.stderr.strip()}
    return {"path": path, "tool": TOOL, "mime": out or None, "raw": out}


def main(paths: list[str]) -> int:
    for p in paths:
        print(json.dumps(detect(p), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
