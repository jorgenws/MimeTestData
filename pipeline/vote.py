#!/usr/bin/env python3
"""Compute consensus ground truth from results/detections.jsonl.

Voting rule (the detector under test should not be among the voters):
    - all detectors with an opinion agree, and there are >= 2 of them
        -> "verified"          (expected_mime = that type)
    - one type has a strict majority (> 50%) of the opinions
        -> "partially-verified" (expected_mime = that type)
    - otherwise
        -> "disputed"           (expected_mime = null; every vote recorded)
A detector that abstains (octet-stream / empty / unknown) does not count as a
vote. A file nobody has an opinion on is "unknown".

Writes results/consensus.jsonl (one record per file) and results/report.md.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from common import (CONSENSUS, DETECTIONS, MANIFEST, REPORT, read_jsonl,
                    rel, write_jsonl)
from normalize import normalize

MIN_VOTERS_FOR_VERIFIED = 2


def classify(votes: dict[str, str]) -> tuple[str, str | None, float, Counter]:
    """votes = {tool: normalized_mime} for tools that did NOT abstain."""
    opinions = list(votes.values())
    tally = Counter(opinions)
    if not opinions:
        return "unknown", None, 0.0, tally
    top_mime, top_count = tally.most_common(1)[0]
    agreement = top_count / len(opinions)
    if top_count == len(opinions) and len(opinions) >= MIN_VOTERS_FOR_VERIFIED:
        return "verified", top_mime, agreement, tally
    if agreement > 0.5:
        return "partially-verified", top_mime, agreement, tally
    return "disputed", None, agreement, tally


def main() -> int:
    manifest = {r["id"]: r for r in read_jsonl(MANIFEST)}
    detections = read_jsonl(DETECTIONS)

    by_id: dict[str, list[dict]] = defaultdict(list)
    for d in detections:
        by_id[d["id"]].append(d)

    tools_seen: set[str] = set()
    out: list[dict] = []
    for fid, meta in manifest.items():
        rows = by_id.get(fid, [])
        # Normalize from the detector's RAW output here (not in collect), so the
        # alias table can be tuned and re-voted without a costly re-collect.
        votes: dict[str, str] = {}
        abstained: list[str] = []
        for r in rows:
            tools_seen.add(r["tool"])
            norm = normalize(r.get("mime_raw"))
            if norm is None:
                abstained.append(r["tool"])
            else:
                votes[r["tool"]] = norm

        verdict, expected, agreement, tally = classify(votes)
        out.append({
            "id": fid,
            "file": meta["file"],
            "category": meta.get("category"),
            "declared_ext": meta.get("declared_ext"),
            "source": meta.get("origin", {}).get("source"),
            "verdict": verdict,
            "expected_mime": expected,
            "agreement": round(agreement, 3),
            "n_opinions": len(votes),
            "votes": dict(sorted(votes.items())),
            "abstained": sorted(abstained),
            "tally": dict(tally),
        })

    out.sort(key=lambda r: r["file"])
    write_jsonl(CONSENSUS, out)
    write_report(out, sorted(tools_seen))
    v = Counter(r["verdict"] for r in out)
    print(f"consensus: {len(out)} files -> {rel(CONSENSUS)}")
    print(f"  verified={v['verified']} partially-verified={v['partially-verified']} "
          f"disputed={v['disputed']} unknown={v['unknown']}")
    print(f"report -> {rel(REPORT)}")
    return 0


def write_report(out: list[dict], tools: list[str]) -> None:
    verdicts = Counter(r["verdict"] for r in out)
    total = len(out)

    # per-category verdict breakdown
    cat = defaultdict(Counter)
    for r in out:
        cat[r["category"]][r["verdict"]] += 1

    # per-tool coverage (how often each tool offered an opinion)
    coverage = Counter()
    for r in out:
        for t in r["votes"]:
            coverage[t] += 1

    lines: list[str] = []
    lines.append("# MimeTestData consensus report\n")
    lines.append(f"- Files: **{total}**")
    lines.append(f"- Detectors (voters): {', '.join(tools)}")
    lines.append("- Rule: unanimous (≥2) → `verified`; strict majority >50% → "
                 "`partially-verified`; else `disputed`. The detector under test "
                 "should not be among the voters.\n")

    lines.append("## Verdicts\n")
    lines.append("| verdict | files | % |")
    lines.append("| --- | ---: | ---: |")
    for v in ("verified", "partially-verified", "disputed", "unknown"):
        n = verdicts[v]
        pct = (100 * n / total) if total else 0
        lines.append(f"| {v} | {n} | {pct:.1f}% |")

    lines.append("\n## By category\n")
    lines.append("| category | verified | partial | disputed | unknown | total |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
    for c in sorted(cat):
        cc = cat[c]
        tot = sum(cc.values())
        lines.append(f"| {c} | {cc['verified']} | {cc['partially-verified']} | "
                     f"{cc['disputed']} | {cc['unknown']} | {tot} |")

    lines.append("\n## Detector coverage (files each gave an opinion on)\n")
    lines.append("| detector | opinions | % of files |")
    lines.append("| --- | ---: | ---: |")
    for t in tools:
        n = coverage[t]
        pct = (100 * n / total) if total else 0
        lines.append(f"| {t} | {n} | {pct:.1f}% |")

    disputed = [r for r in out if r["verdict"] == "disputed"]
    lines.append(f"\n## Disputed files ({len(disputed)})\n")
    if disputed:
        lines.append("| file | declared | votes |")
        lines.append("| --- | --- | --- |")
        for r in disputed[:200]:
            votestr = ", ".join(f"{t}={m}" for t, m in r["votes"].items())
            lines.append(f"| {r['file']} | {r['declared_ext']} | {votestr} |")
        if len(disputed) > 200:
            lines.append(f"\n_(+{len(disputed) - 200} more; see consensus.jsonl)_")
    else:
        lines.append("_None._")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
