#!/usr/bin/env python3
"""Grade detectors against the consensus ground truth -- fairly on specificity.

The naive test ("does the detector's string == expected_mime?") punishes a
detector for being *more precise* than the corpus settled on, and gives a vague
answer the same zero as a flat-out wrong one. Both are unfair. Using the
specificity order (specificity.py) we grade each answer `d` against the expected
type `e` as one of:

    exact      d == e
    finer      d is a strict subtype of e  (MORE specific than consensus)
    coarser    d is a strict supertype of e (correct but vaguer)
    wrong      d is on a different chain
    (abstain)  d had no opinion -- not counted as wrong, reported separately

and report TWO decoupled axes per detector, so neither vagueness nor guessing
can be hidden:

    correctness = on-chain / answered          (exact + finer + coarser)
    specificity = (exact + finer) / on-chain   (how often it was precise enough)

plus a single graded score (exact/finer = 1.0, coarser = 0.5, wrong = 0) and the
strict exact-match rate next to it, so you can see exactly what the grading
changed. Every detector -- voters and the tool under test alike -- is run through
the identical function; nothing here references any particular library.

    python3 pipeline/score.py            # score every tool in detections.jsonl
    python3 pipeline/score.py mimespy     # just one tool (e.g. the one under test)
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

from common import CONSENSUS, DETECTIONS, RESULTS, read_jsonl, rel
from normalize import normalize
from specificity import is_subtype, is_supertype

SCORES = RESULTS / "scores.md"
GRADE = {"exact": 1.0, "finer": 1.0, "coarser": 0.5, "wrong": 0.0}


def grade(d: str, e: str) -> str:
    if d == e:
        return "exact"
    if is_subtype(d, e):
        return "finer"
    if is_supertype(d, e):
        return "coarser"
    return "wrong"


def score_tool(answers: dict[str, str | None], expected: dict[str, str]) -> dict:
    """answers = {file_id: normalized_mime_or_None}; expected = {file_id: mime}."""
    tallies = defaultdict(int)  # exact/finer/coarser/wrong/abstain/absent
    graded_sum = 0.0
    for fid, e in expected.items():
        if fid not in answers:
            tallies["absent"] += 1
            continue
        d = answers[fid]
        if d is None:
            tallies["abstain"] += 1
            continue
        g = grade(d, e)
        tallies[g] += 1
        graded_sum += GRADE[g]

    answered = tallies["exact"] + tallies["finer"] + tallies["coarser"] + tallies["wrong"]
    on_chain = tallies["exact"] + tallies["finer"] + tallies["coarser"]
    precise = tallies["exact"] + tallies["finer"]
    return {
        "answered": answered,
        "scored_files": len(expected),
        **{k: tallies[k] for k in
           ("exact", "finer", "coarser", "wrong", "abstain", "absent")},
        "correctness": (on_chain / answered) if answered else 0.0,
        "specificity": (precise / on_chain) if on_chain else 0.0,
        "exact_rate": (tallies["exact"] / answered) if answered else 0.0,
        "graded": (graded_sum / answered) if answered else 0.0,
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("tools", nargs="*", metavar="TOOL",
                    help="detector(s) to score (default: every tool in detections)")
    ap.add_argument("--consensus", type=Path, default=CONSENSUS, metavar="PATH",
                    help="labels to grade against (default the committed general "
                         f"{rel(CONSENSUS)}; point at an --exclude run's output to "
                         "grade a detector against labels it didn't shape).")
    ap.add_argument("--scores", type=Path, default=SCORES, metavar="PATH",
                    help=f"where to write the scores table (default {rel(SCORES)}).")
    args = ap.parse_args(argv)

    consensus = read_jsonl(args.consensus)
    # Ground truth = every file the corpus gave a concrete expected type.
    expected = {r["id"]: r["expected_mime"] for r in consensus if r["expected_mime"]}
    if not expected:
        print(f"no labelled files in {args.consensus}; run vote first", file=sys.stderr)
        return 1

    detections = read_jsonl(DETECTIONS)
    by_tool: dict[str, dict[str, str | None]] = defaultdict(dict)
    for d in detections:
        by_tool[d["tool"]][d["id"]] = normalize(d.get("mime_raw"))

    wanted = args.tools or sorted(by_tool)
    rows = [(t, score_tool(by_tool.get(t, {}), expected)) for t in wanted]
    # Rank by correctness, then specificity -- the honest headline order.
    rows.sort(key=lambda tr: (tr[1]["correctness"], tr[1]["specificity"]), reverse=True)

    write_report(rows, len(expected), args.scores)
    print(f"scored {len(rows)} tool(s) over {len(expected)} labelled files -> {args.scores}\n")
    print(f"{'tool':16s} {'correct':>8s} {'specific':>9s} {'exact':>7s} {'graded':>7s}")
    for t, s in rows:
        print(f"{t:16s} {s['correctness']:8.1%} {s['specificity']:9.1%} "
              f"{s['exact_rate']:7.1%} {s['graded']:7.3f}")
    return 0


def write_report(rows: list[tuple[str, dict]], n_labelled: int,
                 scores_path: Path = SCORES) -> None:
    L = [
        "# MimeTestData detector scores\n",
        f"- Ground-truth files (concrete `expected_mime`): **{n_labelled}**",
        "- `correctness` = on-chain / answered (exact + finer + coarser)",
        "- `specificity` = (exact + finer) / on-chain — how often it was precise enough",
        "- `graded` = mean of exact/finer=1.0, coarser=0.5, wrong=0 over answered files",
        "- `exact` = strict string-equality rate, shown so you can see what grading changed",
        "- A detector being graded must NOT be in the voter set that produced these labels.\n",
        "| tool | correctness | specificity | exact | graded | exact | finer | coarser | wrong | abstain | absent |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for t, s in rows:
        L.append(
            f"| {t} | {s['correctness']:.1%} | {s['specificity']:.1%} | "
            f"{s['exact_rate']:.1%} | {s['graded']:.3f} | {s['exact']} | {s['finer']} | "
            f"{s['coarser']} | {s['wrong']} | {s['abstain']} | {s['absent']} |"
        )
    scores_path.parent.mkdir(parents=True, exist_ok=True)
    scores_path.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
