"""Canonicalize MIME types so different detectors can be compared.

Each detector (libmagic, puremagic, filetype, file-type, ...) has its own
spelling for the same type: audio/x-wav vs audio/wav, image/x-ms-bmp vs
image/bmp, application/x-gzip vs application/gzip. Voting only works if we map
all of those onto one canonical string first.

ABSTENTION: a detector that returns octet-stream, an empty string, or x-empty
is treated as "no opinion", not as a vote for octet-stream. Those files still
appear in the corpus; the voter just doesn't count toward the verdict.
"""

from __future__ import annotations

# alias -> canonical. Canonical form is whichever spelling is most widely
# understood / IANA-registered where one exists. Extend freely; a MIME not
# listed here is passed through (lowercased, params stripped) unchanged.
ALIASES: dict[str, str] = {
    # images
    "image/jpg": "image/jpeg",
    "image/x-ms-bmp": "image/bmp",
    "image/x-bmp": "image/bmp",
    "image/vnd.microsoft.icon": "image/x-icon",
    "image/icon": "image/x-icon",
    "image/ico": "image/x-icon",
    "image/x-tiff": "image/tiff",
    "image/heif": "image/heic",  # tools split heic/heif; treat as one family
    # audio
    "audio/x-wav": "audio/wav",
    "audio/wave": "audio/wav",
    "audio/vnd.wave": "audio/wav",
    "audio/mp3": "audio/mpeg",
    "audio/x-mpeg": "audio/mpeg",
    "audio/mpeg3": "audio/mpeg",
    "audio/x-mp3": "audio/mpeg",
    "audio/x-m4a": "audio/mp4",
    "audio/m4a": "audio/mp4",
    "audio/x-aac": "audio/aac",
    "audio/x-flac": "audio/flac",
    "audio/x-ogg": "audio/ogg",
    "audio/vorbis": "audio/ogg",
    # video
    "video/matroska": "video/x-matroska",
    "video/avi": "video/x-msvideo",
    "video/msvideo": "video/x-msvideo",
    "video/x-avi": "video/x-msvideo",
    "video/mov": "video/quicktime",
    # archives / compression
    # CFB/OLE compound-file container: filetype-node spells it x-cfb, the
    # freedesktop hierarchy (our specificity source) spells it x-ole-storage.
    # Same container, so unify on the freedesktop spelling; msword/xls/ppt sit
    # under it as more-specific subtypes.
    "application/x-cfb": "application/x-ole-storage",
    "application/x-gzip": "application/gzip",
    "application/bzip2": "application/x-bzip2",
    "application/x-bzip": "application/x-bzip2",
    "application/tar": "application/x-tar",
    "application/x-gtar": "application/x-tar",
    "application/x-zip-compressed": "application/zip",
    "application/x-zip": "application/zip",
    # documents
    "application/x-pdf": "application/pdf",
    "text/rtf": "application/rtf",
    "application/x-rtf": "application/rtf",
    # structured-text synonyms (same media type, different spelling only).
    # text/plain is NOT mapped here: it is a genuine, less-specific opinion.
    "text/xml": "application/xml",
    "text/x-yaml": "application/yaml",
    "application/x-yaml": "application/yaml",
    "text/yaml": "application/yaml",
    "text/x-sh": "application/x-sh",
    "text/x-shellscript": "application/x-sh",
    "application/x-shellscript": "application/x-sh",
    # fonts: the format MIME types churned a lot (x-font-*, application/font-*,
    # then the modern font/* of RFC 8081). These are genuine synonyms.
    # sfnt is the generic TrueType/OpenType outline container. The freedesktop
    # hierarchy (our specificity source) has no sfnt node and models otf as a
    # subtype of ttf, so font/ttf is the family top. "It's an sfnt" therefore
    # maps to that top: a less-specific-but-compatible answer for both ttf and
    # otf, which the specificity graph then ranks below the exact format.
    "application/x-font-ttf": "font/ttf",
    "application/x-font-truetype": "font/ttf",
    "application/x-truetype-font": "font/ttf",
    "application/x-font-otf": "font/otf",
    "application/x-font-opentype": "font/otf",
    "application/vnd.ms-opentype": "font/otf",
    "application/font-woff": "font/woff",
    "application/x-font-woff": "font/woff",
    "application/font-woff2": "font/woff2",
    "font/sfnt": "font/ttf",
    "application/font-sfnt": "font/ttf",
    "application/x-font-sfnt": "font/ttf",
}

# A non-answer: counts as abstention, never as a vote.
ABSTAIN = {
    "",
    "application/octet-stream",
    "application/x-empty",
    "binary",
    "unknown",
    "none",
}


def normalize(mime: str | None) -> str | None:
    """Return the canonical MIME, or None if the detector effectively abstained."""
    if mime is None:
        return None
    m = mime.strip().lower()
    # drop any parameters: "text/plain; charset=utf-8" -> "text/plain"
    m = m.split(";", 1)[0].strip()
    if m in ABSTAIN:
        return None
    return ALIASES.get(m, m)
