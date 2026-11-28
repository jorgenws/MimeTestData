# MimeTestData

An open, cross-checked corpus of **real files** with machine-voted type labels,
for testing file-type / MIME detectors. The corpus and its labels are produced
**independently of any detector under test**, so any detector in any language can
use it as ground truth.

## What this is

- **Real files, not generated ones.** Every file is a genuine artifact pulled
  from an open dataset (see [Sources](#sources)), so the corpus reflects the
  quirks of real-world encoders and tools rather than one library's idea of a
  format.
- **Labels by consensus of independent detectors.** Each file is run through
  several detectors from different ecosystems. Where they agree, we have a
  trustworthy expected type; where they disagree, that disagreement is itself
  recorded and is often the most interesting test material.
- **Reproducible and self-contained.** Everything runs in a throwaway container
  image, so no detector, runtime, or dataset is installed on your host. Delete
  the image and your machine is clean.
- **The repo references the files; it doesn't store them.** The ~1.7 GB of real
  files are not committed. Instead `manifest/corpus.jsonl` records every file's
  source, upstream URL and SHA-256, and `./run.sh fetch` materializes the exact
  corpus locally. The SHA-256s double as an integrity lock.

## Detectors (voters)

Each is a distinct implementation from a different ecosystem; all vote equally.

| Detector | Ecosystem | Notes |
| --- | --- | --- |
| `file` / libmagic | C | the classic |
| `puremagic` | Python | pure-Python, independent of libmagic |
| `filetype` | Python | header-signature based; abstains on text/docs |
| `file-type` | Node.js | header-signature based; abstains on text/docs |
| Apache Tika | Java | content detection |
| ExifTool | Perl | reports `MIMEType` for many formats |
| siegfried (`sf`) | Go | PRONOM-based |

**Keep the detector under test out of the voter set.** The corpus is ground truth
*for* the detector you're testing, so its labels must not include that detector's
own opinion. The seven detectors above vote equally; if the tool you want to test
is one of them — or shares a signature source with one (siegfried, for instance,
identifies via PRONOM) — drop that voter from `collect.py` and recompute, so you
aren't grading it partly against itself.

## Consensus rule

Detectors' answers are normalized to a canonical MIME (see
[`pipeline/normalize.py`](pipeline/normalize.py)); a detector that returns
`application/octet-stream`, empty, or "unknown" is treated as **abstaining**, not
as a vote. Among the detectors that *do* have an opinion:

| Verdict | Condition |
| --- | --- |
| `verified` | all opinions agree **and** there are ≥ 2 of them |
| `partially-verified` | one type has a strict majority (> 50%) of the opinions |
| `disputed` | no majority |
| `unknown` | nobody had an opinion |

The latest run's summary is in [`results/report.md`](results/report.md); the full
per-file record (every tool's answer, the tally, the verdict) is in
[`results/consensus.jsonl`](results/consensus.jsonl).

## How it works

Three stages, all run inside the container, each writing a file the next reads:

1. **fetch** (`pipeline/fetch.py`) downloads each source at a **pinned** version
   (see [Reproducibility](#reproducibility)) into `corpus/sourced/<source>/`,
   drops repo cruft, de-duplicates by SHA-256, and writes one
   `manifest/corpus.jsonl` row per file with its provenance.
2. **collect** (`pipeline/collect.py`) runs every installed detector over every
   file and records each tool's raw answer in `results/detections.jsonl`. Tika
   runs as a single server (one JVM for the whole batch) rather than per file.
3. **vote** (`pipeline/vote.py`) normalizes each raw answer to a canonical MIME,
   applies the [consensus rule](#consensus-rule), and writes the per-file verdict
   to `results/consensus.jsonl` plus a summary to `results/report.md`.

Normalization happens in **vote**, not collect — so the alias table in
`normalize.py` can be tuned and the labels recomputed in seconds (`./run.sh
vote`) without re-running the detectors.

## Layout

```
corpus/sourced/<source>/   real files (NOT committed; created by ./run.sh fetch)
manifest/corpus.jsonl      one row per file: id, sha256, bytes, declared_ext, origin{source,license,homepage,upstream}
detectors/                 one adapter per detector; prints JSONL {path,tool,mime,raw}
pipeline/
  fetch.py                 download open datasets -> corpus + manifest
  normalize.py             canonical-MIME alias table + abstention rules
  collect.py               run every available detector -> results/detections.jsonl
  vote.py                  consensus -> results/consensus.jsonl + report.md
results/
  detections.jsonl         every (file, detector) answer, raw and normalized
  consensus.jsonl          per-file verdict + expected_mime + all votes
  report.md                human-readable summary
Containerfile, run.sh      the throwaway toolbox image and its wrapper
```

## Usage

Requires only [Podman](https://podman.io/) (or Docker) on the host. A fresh
clone has the manifest and results but no corpus files yet; `fetch` (or
`pipeline`) downloads them into `corpus/` using the manifest's source list.

```bash
./run.sh build              # build the toolbox image (detectors + fetch tools)
./run.sh pipeline           # fetch -> collect -> vote (the whole run)

# or step by step:
./run.sh fetch [sources...] # download datasets (default: all); e.g. ./run.sh fetch opf tika
./run.sh collect            # run every detector over the corpus
./run.sh vote               # recompute consensus + report
./run.sh shell              # poke around inside the container
```

## Reproducibility

Because the files aren't committed, re-running `fetch` has to reproduce the
*exact* corpus the committed manifest and results were computed against — not
"whatever those projects look like today". So **every source is pinned to an
exact revision, never a moving branch**:

- Git sources (OPF, Tika, exif-samples, the Source Serif fonts) are fetched at a
  specific **commit SHA**, not `HEAD`/`main`/`master`.
- Direct downloads are pinned to an immutable URL or exact version (Govdocs1's
  fixed zip, a dated PngSuite release, `@fontsource/roboto@5.3.0`).

The pins live in one place — the `PINS` table at the top of
[`pipeline/fetch.py`](pipeline/fetch.py) — and each file's `origin.upstream` in
the manifest points at that pinned revision. As a second line of defence, every
file carries a SHA-256, so even if an upstream silently changed bytes under a ref
you'd see it as a hash mismatch rather than a silently different corpus.

**Updating a source:** bump its SHA/version in `PINS`, then
`./run.sh pipeline` to re-fetch, re-run the detectors and regenerate the labels,
and commit the new manifest + results together.

## Sources

All chosen to be openly licensed / freely redistributable; per-file provenance
(source, license, homepage, upstream URL) is recorded in `manifest/corpus.jsonl`.

| Source | License | What it contributes |
| --- | --- | --- |
| [OPF format-corpus](https://github.com/openpreserve/format-corpus) | CC0-1.0 | purpose-built format-identification samples across many formats & tools |
| [Apache Tika test-documents](https://github.com/apache/tika) | Apache-2.0 | hundreds of real office / pdf / image / audio / email / legacy files |
| [Govdocs1](https://digitalcorpora.org/corpora/file-corpora/files/) | freely redistributable | a 1,000-file slice of real .gov documents (real-world diversity) |
| PngSuite, [exif-samples](https://github.com/ianare/exif-samples), open fonts | permissive | targeted variety where the anchors are thin (PNG variants, camera EXIF, ttf/otf/woff/woff2) |

## Using it to test a detector

Run `./run.sh fetch` once to materialize the files, then read
`results/consensus.jsonl`: for each file, `expected_mime` is the agreed type (on
`verified` / `partially-verified` rows) and `file` is its path. Run your detector
over that file, normalize its answer, and compare. Check each file's `sha256`
from `manifest/corpus.jsonl` to confirm you got the same bytes the labels were
computed against. `disputed` rows are best treated as informational — they are
exactly the files reasonable implementations disagree on.

## Licensing

The pipeline code is MIT. The corpus files remain under their upstream licenses,
recorded per file in the manifest. See [Sources](#sources).
