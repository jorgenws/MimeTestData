#!/usr/bin/env python3
"""Detector adapter: ExifTool (Perl ecosystem).

ExifTool reports a MIMEType for a wide range of media/document formats. One
process handles every file via JSON output keyed by SourceFile.
"""
import json
import subprocess
import sys

TOOL = "exiftool"


def detect_all(paths: list[str]) -> list[dict]:
    try:
        out = subprocess.run(
            ["exiftool", "-j", "-n", "-MIMEType", *paths],
            capture_output=True, text=True,
        ).stdout.strip()
        data = json.loads(out) if out else []
    except Exception as e:
        return [{"path": p, "tool": TOOL, "mime": None, "raw": None, "error": str(e)} for p in paths]
    by_src = {d.get("SourceFile"): d.get("MIMEType") for d in data}
    rows = []
    for p in paths:
        mime = by_src.get(p)
        rows.append({"path": p, "tool": TOOL, "mime": mime or None, "raw": mime})
    return rows


def main(paths: list[str]) -> int:
    for row in detect_all(paths):
        print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
