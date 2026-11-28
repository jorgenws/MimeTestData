#!/usr/bin/env python3
"""Detector adapter: siegfried / sf (Go ecosystem, PRONOM-based).

A distinct implementation, so it votes like any other detector. It reports a
PRONOM PUID plus (where known) a MIME type; we vote on the MIME. Only runs if
`sf` is installed. Needs a signature file -- the image bundles one via
SIEGFRIED_HOME so no runtime network is required.
"""
import json
import shutil
import subprocess
import sys

TOOL = "siegfried"


def detect_all(paths: list[str]) -> list[dict]:
    if shutil.which("sf") is None:
        return []  # not installed; pipeline skips this tool entirely
    try:
        out = subprocess.run(["sf", "-json", *paths], capture_output=True, text=True).stdout
        doc = json.loads(out)
    except Exception as e:
        return [{"path": p, "tool": TOOL, "mime": None, "raw": None, "error": str(e)} for p in paths]

    rows = []
    for f in doc.get("files", []):
        matches = f.get("matches", [])
        mime = puid = None
        for m in matches:
            puid = m.get("id") or puid
            if m.get("mime"):
                mime = m["mime"]
                break
        rows.append({
            "path": f.get("filename"), "tool": TOOL,
            "mime": mime or None, "raw": f"{mime or ''} puid={puid or ''}",
        })
    return rows


def main(paths: list[str]) -> int:
    for row in detect_all(paths):
        print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
