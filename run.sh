#!/usr/bin/env bash
# Thin wrapper around the toolbox container. The repo is mounted at /work;
# everything else (detectors, generators, JRE, Tika) lives in the image.
#
#   ./run.sh build              build/rebuild the image
#   ./run.sh pipeline           fetch -> collect -> vote (the whole run)
#   ./run.sh fetch [sources...] download open datasets into the corpus
#   ./run.sh collect            run every available detector over the corpus
#   ./run.sh vote [--exclude T] compute consensus + report (optionally leaving
#                               tool T out, to grade it against these labels)
#   ./run.sh score [tools...]   grade detectors against the consensus labels
#   ./run.sh shell              interactive shell in the container
#   ./run.sh exec <cmd...>      run an arbitrary command in the container
set -euo pipefail

IMAGE=localhost/mimetestdata:latest
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

run() { podman run --rm -v "$REPO:/work" "$IMAGE" "$@"; }

cmd=${1:-pipeline}; shift || true
case "$cmd" in
  build)    exec podman build -t "$IMAGE" "$REPO" ;;
  fetch)    run python3 pipeline/fetch.py "$@" ;;
  collect)  run python3 pipeline/collect.py ;;
  vote)     run python3 pipeline/vote.py "$@" ;;
  score)    run python3 pipeline/score.py "$@" ;;
  pipeline)
    # The committed GENERAL labels: the neutral voter panel, with only the tool
    # under test (both mimespy voters) left out. siegfried stays -- it's a normal
    # voter for general ground truth.
    #
    # To grade mimespy fairly, siegfried must also go (it shares mimespy's PRONOM
    # source), so that run writes to a SEPARATE path to avoid clobbering these
    # general labels:
    #   ./run.sh vote --exclude mimespy-spy mimespy-investigate siegfried \
    #       --consensus results/mimespy/consensus.jsonl --report results/mimespy/report.md
    #   ./run.sh score --consensus results/mimespy/consensus.jsonl \
    #       --scores results/mimespy/scores.md mimespy-spy mimespy-investigate
    run python3 pipeline/fetch.py
    run python3 pipeline/collect.py
    run python3 pipeline/vote.py --exclude mimespy-spy mimespy-investigate
    ;;
  shell)    exec podman run --rm -it -v "$REPO:/work" "$IMAGE" bash ;;
  exec)     run "$@" ;;
  *) echo "unknown command: $cmd" >&2; exit 2 ;;
esac
