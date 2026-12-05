#!/usr/bin/env python3
"""Compute consensus ground truth from results/detections.jsonl.

Voting is **specificity-aware** (see specificity.py): a less-specific vote does
not contradict a more-specific one on the same chain -- "it's text/plain" and
"it's text/csv" are the same answer at different resolution, so the generic vote
*corroborates* the specific one instead of splitting it into a dispute. The
label we keep is the most specific type the opinions back.

Rule (the detector under test should not be among the voters):
    - pick the most specific type `c` that (a) >=2 opinions assert at `c` or
      finer, and (b) a strict majority of opinions are consistent with `c`
      (equal to it, or one of its ancestors/descendants on the same chain):
        - every opinion consistent with `c`, and >= 2 opinions -> "verified"
        - otherwise (still a strict majority)      -> "partially-verified"
      `expected_mime` = `c`.
    - if no type clears that bar, fall back to a flat count of the raw opinions:
      unanimous (>=2) -> "verified"; strict majority -> "partially-verified";
      else -> "disputed" (expected_mime = null; every vote recorded).
A detector that abstains (octet-stream / empty / unknown) does not count as a
vote. A file nobody has an opinion on is "unknown".

Leave-one-out: to grade a detector fairly, collect it alongside the others and
then keep it OUT of its own ground truth:

    ./run.sh vote --exclude mimespy && ./run.sh score mimespy

Writes results/consensus.jsonl (one record per file) and results/report.md.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

from common import (CONSENSUS, DETECTIONS, MANIFEST, REPORT, read_jsonl,
                    rel, write_jsonl)
from normalize import normalize
from specificity import ancestors, compatible, depth, is_subtype

MIN_VOTERS_FOR_VERIFIED = 2


def classify(votes: dict[str, str]) -> tuple[str, str | None, float, Counter]:
    """votes = {tool: normalized_mime} for tools that did NOT abstain."""
    opinions = list(votes.values())
    tally = Counter(opinions)
    n = len(opinions)
    if n == 0:
        return "unknown", None, 0.0, tally

    # How many opinions assert `c` or something strictly more specific; and how
    # many are merely consistent with `c` (on its chain, either direction).
    def asserted_or_finer(c: str) -> int:
        return sum(1 for o in opinions if o == c or is_subtype(o, c))

    def backing(c: str) -> int:
        return sum(1 for o in opinions if compatible(c, o))

    # Candidates: every voted type, plus any ancestor they share (so a set of
    # distinct xml dialects can collapse onto application/xml). An ancestor is
    # only choosable if >= 2 opinions actually land on it or finer -- a lone
    # specific vote can be corroborated by vaguer ones, never conjured by them.
    candidates: set[str] = set(opinions)
    for o in opinions:
        candidates |= ancestors(o)

    best: tuple[tuple[int, int], str, int] | None = None
    for c in sorted(candidates):  # sorted -> ties resolve deterministically
        if asserted_or_finer(c) < MIN_VOTERS_FOR_VERIFIED:
            continue
        b = backing(c)
        if b * 2 <= n:  # not a strict majority
            continue
        key = (depth(c), b)  # most specific wins; then best-backed
        if best is None or key > best[0]:
            best = (key, c, b)

    if best is not None:
        _, c, b = best
        agreement = b / n
        if b == n and n >= MIN_VOTERS_FOR_VERIFIED:
            return "verified", c, agreement, tally
        return "partially-verified", c, agreement, tally

    # Fallback: no type cleared the specificity bar -> flat count of raw votes
    # (this reproduces the old rule, incl. the lone-voter -> partial case).
    top_mime, top_count = tally.most_common(1)[0]
    agreement = top_count / n
    if top_count == n and n >= MIN_VOTERS_FOR_VERIFIED:
        return "verified", top_mime, agreement, tally
    if agreement > 0.5:
        return "partially-verified", top_mime, agreement, tally
    return "disputed", None, agreement, tally


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--exclude", nargs="+", default=[], metavar="TOOL",
        help="tool(s) to leave OUT of the consensus. Use this to grade a "
             "detector that was collected alongside the voters: its answers "
             "stay in detections.jsonl but don't shape its own ground truth "
             "(leave-one-out). Pair with `score.py <tool>`.")
    ap.add_argument(
        "--consensus", type=Path, default=CONSENSUS, metavar="PATH",
        help="where to write the per-file consensus JSONL "
             f"(default {rel(CONSENSUS)}). Point an --exclude run at a different "
             "path so it doesn't overwrite the committed general labels.")
    ap.add_argument(
        "--report", type=Path, default=REPORT, metavar="PATH",
        help=f"where to write the summary report (default {rel(REPORT)}).")
    args = ap.parse_args(argv)
    excluded = set(args.exclude)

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
            if r["tool"] in excluded:  # not a voter in this run
                continue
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
            "tally": dict(sorted(tally.items())),
        })

    out.sort(key=lambda r: r["file"])
    write_jsonl(args.consensus, out)
    write_report(out, sorted(tools_seen), sorted(excluded), args.report)
    v = Counter(r["verdict"] for r in out)
    print(f"consensus: {len(out)} files -> {args.consensus}")
    if excluded:
        print(f"  excluded from voting: {', '.join(sorted(excluded))}")
    print(f"  verified={v['verified']} partially-verified={v['partially-verified']} "
          f"disputed={v['disputed']} unknown={v['unknown']}")
    print(f"report -> {args.report}")
    return 0


def write_report(out: list[dict], tools: list[str], excluded: list[str],
                 report_path: Path = REPORT) -> None:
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
    if excluded:
        lines.append(f"- Excluded from voting (leave-one-out): "
                     f"**{', '.join(excluded)}** — safe to grade against these labels")
    lines.append("- Rule: specificity-aware consensus (a vaguer vote corroborates "
                 "a finer one on the same chain). Most specific type ≥2 opinions "
                 "back: all consistent (≥2) → `verified`; strict majority → "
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

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
