#!/usr/bin/env python3
"""Vendor the MIME specificity graph from an external authority.

Where the DAG comes from -- we do NOT hand-author it:

  * freedesktop.org **shared-mime-info** ships a maintained `<sub-class-of>`
    relation ("a CSV is plain text", "a .docx is a zip", "an .otf is a .ttf").
    That relation IS the specificity graph; we just read it.
  * The IANA **structured-syntax-suffix** rule (RFC 6838) -- `*+xml` is an
    `application/xml`, `*+json` is an `application/json`, etc. -- is applied
    dynamically at query time in specificity.py, so it is NOT materialized
    here; it covers long-tail types shared-mime-info has no node for.

We deliberately do NOT source this from Apache Tika's equivalent `sub-class-of`
table: Tika is one of our voters, so grading against Tika's hierarchy would be
circular. `file`/libmagic detects via its own magic, not via this graph, so
using freedesktop does not grade any voter against itself.

Edges are emitted in CANONICAL MIME space (run through normalize.normalize), so
the graph speaks the same language as the votes -- e.g. the freedesktop
`application/x-cfb`/`x-ole-storage` and `font/sfnt`/`font/ttf` spellings collapse
exactly as the alias table says they should.

Run this to (re)generate pipeline/specificity_edges.py:

    python3 pipeline/extract_specificity.py [path-to-freedesktop.org.xml]

Default source path is the system shared-mime-info db. The generated file
records the source's SHA-256 as an integrity/version lock, matching how the
corpus pins its sources.
"""

from __future__ import annotations

import hashlib
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from common import ROOT
from normalize import normalize

DEFAULT_SOURCE = Path("/usr/share/mime/packages/freedesktop.org.xml")
OUT = ROOT / "pipeline" / "specificity_edges.py"
NS = {"m": "http://www.freedesktop.org/standards/shared-mime-info"}


def extract(source: Path) -> tuple[list[tuple[str, str]], str]:
    """Return (canonical (child, parent) edges, source sha256)."""
    sha = hashlib.sha256(source.read_bytes()).hexdigest()
    root = ET.parse(source).getroot()

    edges: set[tuple[str, str]] = set()
    for mt in root.findall("m:mime-type", NS):
        child = normalize(mt.get("type"))
        if child is None:
            continue
        for sc in mt.findall("m:sub-class-of", NS):
            parent = normalize(sc.get("type"))
            # Drop self-loops created by aliasing (e.g. an x-cfb that aliases
            # onto its own normalized parent) and abstain-mapped endpoints.
            if parent is None or parent == child:
                continue
            edges.add((child, parent))

    return sorted(edges), sha


def render(edges: list[tuple[str, str]], source: Path, sha: str) -> str:
    lines = [
        '"""Vendored MIME specificity edges -- GENERATED, do not edit by hand.',
        "",
        "Child -> parent (`child` is the more specific type) in canonical MIME",
        "space. Regenerate with pipeline/extract_specificity.py.",
        "",
        f"Source : {source.name} (freedesktop.org shared-mime-info)",
        f"SHA-256: {sha}",
        f"Edges  : {len(edges)}",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        f"SOURCE_SHA256 = {sha!r}",
        "",
        "# (child, parent): child is a more-specific, compatible subtype of parent.",
        "EDGES: tuple[tuple[str, str], ...] = (",
    ]
    lines += [f"    ({c!r}, {p!r})," for c, p in edges]
    lines += [")", ""]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    source = Path(argv[1]) if len(argv) > 1 else DEFAULT_SOURCE
    if not source.exists():
        print(
            f"error: {source} not found. Install shared-mime-info, or pass the "
            "path to a freedesktop.org.xml.",
            file=sys.stderr,
        )
        return 1

    edges, sha = extract(source)
    OUT.write_text(render(edges, source, sha))
    print(f"specificity: {len(edges)} edges from {source} -> {OUT.relative_to(ROOT)}")
    print(f"  source sha256 {sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
