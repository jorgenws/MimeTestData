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
    # Default run excludes the tool under test (both mimespy voters) AND
    # siegfried, which shares mimespy's PRONOM signature source, so mimespy is
    # never graded partly against itself. Then:
    #   ./run.sh score mimespy-spy mimespy-investigate
    # Drop the --exclude to treat mimespy as just another voter.
    run python3 pipeline/fetch.py
    run python3 pipeline/collect.py
    run python3 pipeline/vote.py --exclude mimespy-spy mimespy-investigate siegfried
    ;;
  shell)    exec podman run --rm -it -v "$REPO:/work" "$IMAGE" bash ;;
  exec)     run "$@" ;;
  *) echo "unknown command: $cmd" >&2; exit 2 ;;
esac
