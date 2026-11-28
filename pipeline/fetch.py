#!/usr/bin/env python3
"""Download real files from open datasets into corpus/sourced/<source>/ and
(re)build manifest/corpus.jsonl with provenance for every file.

We never generate files here. Every file is a genuine artifact from an open
dataset, so the corpus reflects real-world encoder/tool diversity.

Usage (inside the container, via ../run.sh):
    python3 pipeline/fetch.py                # all sources
    python3 pipeline/fetch.py opf tika       # only the named sources

Re-running a source re-harvests it; other sources already in the manifest are
preserved. Files are de-duplicated globally by SHA-256.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, Iterator

from common import MANIFEST, ROOT, SOURCED, read_jsonl, sha256_file, write_jsonl, rel

# ---------------------------------------------------------------------------
# category is organisational only (for the report); it is NOT ground truth.
EXT_CATEGORY = {
    **{e: "image" for e in "png jpg jpeg gif bmp tif tiff webp ico heic heif jp2 jpx psd svg".split()},
    **{e: "audio" for e in "mp3 wav flac ogg oga m4a aac opus wma aiff".split()},
    **{e: "video" for e in "mp4 m4v mkv webm avi mov ogv wmv flv 3gp mpg mpeg".split()},
    **{e: "font" for e in "ttf otf woff woff2 eot".split()},
    **{e: "archive" for e in "zip gz bz2 xz tar 7z rar jar epub".split()},
    **{e: "document" for e in (
        "pdf rtf doc docx xls xlsx ppt pptx odt ods odp txt csv html htm xml "
        "msg eml ps epub mobi djvu one vsd pub"
    ).split()},
}


def category_for(ext: str) -> str:
    return EXT_CATEGORY.get(ext.lower().lstrip("."), "other")


# Repo cruft that is not an intended format sample (SCM/IDE metadata, docs).
CRUFT_NAMES = {".ds_store", "thumbs.db", "readme", "license", "licence",
               ".project", ".classpath", ".gitignore", ".gitattributes"}
CRUFT_EXTS = {".md", ".markdown", ".yml", ".yaml", ".git"}


def keep_sample(p: Path) -> bool:
    """Keep real sample files; drop version-control/IDE/doc cruft that happens
    to live in these dataset repos alongside the samples."""
    if ".git" in p.parts:
        return False
    name = p.name.lower()
    if name.startswith(".") or name in CRUFT_NAMES:
        return False
    if p.suffix.lower() in CRUFT_EXTS:
        return False
    return True


# ---------------------------------------------------------------------------
def run(cmd: list[str], cwd: Path | None = None) -> None:
    print("  $", " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True)


def harvest(src_root: Path, dest: Path, keep: Callable[[Path], bool],
            upstream_base: str) -> Iterator[tuple[Path, str]]:
    """Copy every file under src_root that passes `keep` into dest, mirroring
    its relative path. Yields (destination_path, upstream_url_or_path)."""
    for p in sorted(src_root.rglob("*")):
        if not p.is_file() or not keep(p):
            continue
        relpath = p.relative_to(src_root)
        target = dest / relpath
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
        yield target, f"{upstream_base}/{relpath.as_posix()}"


def download(url: str, out: Path) -> bool:
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        run(["curl", "-fsSL", "--retry", "3", "-o", str(out), url])
        return out.exists() and out.stat().st_size > 0
    except subprocess.CalledProcessError:
        print(f"  ! skip (download failed): {url}")
        return False


# ---------------------------------------------------------------------------
# Each handler populates SOURCED/<name>/ and yields (path, upstream) per file.

def fetch_opf(dest: Path) -> Iterator[tuple[Path, str]]:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "format-corpus"
        run(["git", "clone", "--depth", "1",
             "https://github.com/openpreserve/format-corpus.git", str(repo)])
        yield from harvest(repo, dest, keep_sample,
                           "https://github.com/openpreserve/format-corpus/blob/master")


def fetch_tika(dest: Path) -> Iterator[tuple[Path, str]]:
    # Apache Tika keeps real sample files under directories named
    # "test-documents". A blobless sparse clone fetches only those.
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "tika"
        run(["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse",
             "https://github.com/apache/tika.git", str(repo)])
        run(["git", "sparse-checkout", "set", "--no-cone", "**/test-documents/**"],
            cwd=repo)

        def keep(p: Path) -> bool:
            return "test-documents" in p.parts and keep_sample(p)

        yield from harvest(repo, dest, keep,
                           "https://github.com/apache/tika/blob/main")


def fetch_govdocs1(dest: Path) -> Iterator[tuple[Path, str]]:
    # One 1000-file zip of real .gov files (public, freely redistributable).
    url = "https://downloads.digitalcorpora.org/corpora/files/govdocs1/zipfiles/000.zip"
    with tempfile.TemporaryDirectory() as tmp:
        zp = Path(tmp) / "000.zip"
        if not download(url, zp):
            return
        ex = Path(tmp) / "ex"
        ex.mkdir()
        run(["unzip", "-q", str(zp), "-d", str(ex)])
        yield from harvest(ex, dest, lambda p: True,
                           "https://downloads.digitalcorpora.org/corpora/files/govdocs1/zipfiles/000.zip#")


def fetch_pngsuite(dest: Path) -> Iterator[tuple[Path, str]]:
    url = "http://www.schaik.com/pngsuite/PngSuite-2017jul19.zip"
    with tempfile.TemporaryDirectory() as tmp:
        zp = Path(tmp) / "pngsuite.zip"
        if not download(url, zp):
            return
        ex = Path(tmp) / "ex"
        ex.mkdir()
        run(["unzip", "-q", str(zp), "-d", str(ex)])
        yield from harvest(ex, dest, lambda p: p.suffix.lower() == ".png",
                           "http://www.schaik.com/pngsuite")


def fetch_exif(dest: Path) -> Iterator[tuple[Path, str]]:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "exif-samples"
        run(["git", "clone", "--depth", "1",
             "https://github.com/ianare/exif-samples.git", str(repo)])

        def keep(p: Path) -> bool:
            return ".git" not in p.parts and p.suffix.lower() in {".jpg", ".jpeg", ".tif", ".tiff"}

        yield from harvest(repo, dest, keep,
                           "https://github.com/ianare/exif-samples/blob/master")


def fetch_fonts(dest: Path) -> Iterator[tuple[Path, str]]:
    # A handful of real OFL/open fonts across ttf/otf/woff/woff2. Best-effort:
    # any single URL that fails is skipped, the rest still land.
    urls = {
        "SourceSerif4-Regular.ttf":
            "https://raw.githubusercontent.com/adobe-fonts/source-serif/release/TTF/SourceSerif4-Regular.ttf",
        "SourceSerif4-Regular.otf":
            "https://raw.githubusercontent.com/adobe-fonts/source-serif/release/OTF/SourceSerif4-Regular.otf",
        "roboto-latin-400-normal.woff2":
            "https://cdn.jsdelivr.net/npm/@fontsource/roboto/files/roboto-latin-400-normal.woff2",
        "roboto-latin-400-normal.woff":
            "https://cdn.jsdelivr.net/npm/@fontsource/roboto@5/files/roboto-latin-400-normal.woff",
    }
    for name, url in urls.items():
        out = dest / name
        if download(url, out):
            yield out, url


# name -> (handler, license, homepage). Siegfried note handled in vote.py.
SOURCES: dict[str, tuple[Callable[[Path], Iterator[tuple[Path, str]]], str, str]] = {
    "opf":      (fetch_opf,      "CC0-1.0",     "https://github.com/openpreserve/format-corpus"),
    "tika":     (fetch_tika,     "Apache-2.0",  "https://github.com/apache/tika"),
    "govdocs1": (fetch_govdocs1, "public (freely redistributable)", "https://digitalcorpora.org/corpora/file-corpora/files/"),
    "pngsuite": (fetch_pngsuite, "freely usable (PngSuite)", "http://www.schaik.com/pngsuite/"),
    "exif":     (fetch_exif,     "see repo (ianare/exif-samples)", "https://github.com/ianare/exif-samples"),
    "fonts":    (fetch_fonts,    "OFL-1.1 / permissive", "https://fonts.google.com/"),
}


def manifest_row(path: Path, source: str, license_: str, homepage: str,
                 upstream: str) -> dict:
    sha = sha256_file(path)
    ext = path.suffix.lower().lstrip(".")
    return {
        "id": f"{source}-{sha[:12]}",
        "file": rel(path),
        "category": category_for(ext),
        "declared_ext": ext,
        "bytes": path.stat().st_size,
        "sha256": sha,
        "origin": {
            "source": source,
            "license": license_,
            "homepage": homepage,
            "upstream": upstream,
        },
    }


def main(argv: list[str]) -> int:
    requested = argv or list(SOURCES)
    unknown = [s for s in requested if s not in SOURCES]
    if unknown:
        print(f"unknown source(s): {unknown}; known: {list(SOURCES)}", file=sys.stderr)
        return 2

    # Preserve manifest rows for sources we are NOT re-fetching.
    kept = [r for r in read_jsonl(MANIFEST) if r.get("origin", {}).get("source") not in requested]
    seen_sha = {r["sha256"] for r in kept}
    rows = list(kept)

    for name in requested:
        handler, license_, homepage = SOURCES[name]
        dest = SOURCED / name
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        print(f"[{name}] fetching -> {rel(dest)}")
        n_new = n_dup = 0
        for path, upstream in handler(dest):
            row = manifest_row(path, name, license_, homepage, upstream)
            if row["sha256"] in seen_sha:
                path.unlink()  # exact-duplicate file already in corpus
                n_dup += 1
                continue
            seen_sha.add(row["sha256"])
            rows.append(row)
            n_new += 1
        # prune now-empty directories left by de-duplication
        for d in sorted((p for p in dest.rglob("*") if p.is_dir()), reverse=True):
            if not any(d.iterdir()):
                d.rmdir()
        print(f"[{name}] {n_new} files, {n_dup} duplicates skipped")

    rows.sort(key=lambda r: r["file"])
    write_jsonl(MANIFEST, rows)
    print(f"manifest: {len(rows)} files -> {rel(MANIFEST)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
