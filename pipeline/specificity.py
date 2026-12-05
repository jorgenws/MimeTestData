"""The MIME specificity partial order, and the questions we ask of it.

A flat string comparison can't tell that `text/csv` and `text/plain` aren't a
disagreement -- a CSV genuinely IS plain text, just identified more precisely.
MIME types form a partial order: `a` is an *ancestor* of `b` when `a` is a
correct-but-less-specific answer for the same bytes (`text/plain` is an ancestor
of `text/csv`; `application/xml` of `application/xhtml+xml`; `font/ttf` of
`font/otf`; `application/zip` of `application/epub+zip`).

Two independent, format-derived authorities supply the order; nothing here is
vibe-authored (see extract_specificity.py for provenance):

  * explicit `<sub-class-of>` edges vendored from freedesktop shared-mime-info
    (specificity_edges.EDGES);
  * the IANA structured-syntax-suffix rule (RFC 6838), applied dynamically so a
    `foo+xml` no detector-specific table lists is still known to be xml.

All inputs are assumed already canonical (normalize.normalize). Relations are
STRICT: a type is never its own ancestor/descendant.
"""

from __future__ import annotations

from functools import lru_cache

from specificity_edges import EDGES

# IANA structured-syntax suffixes (RFC 6838 §4.2.8): "<base>+<suffix>" is a
# more-specific form of the media type the suffix names. Kept to the registered
# container suffixes that actually show up as detector output.
SUFFIX_PARENTS: dict[str, str] = {
    "xml": "application/xml",
    "json": "application/json",
    "zip": "application/zip",
    "gzip": "application/gzip",
    "cbor": "application/cbor",
    "der": "application/der",
}

# Objectively-true edges that BOTH authorities miss but detectors still emit.
# Each must be justifiable from the format spec alone, not from any tool's
# behaviour. Empty for now; the mechanism exists so additions are reviewable.
EXTRA_EDGES: tuple[tuple[str, str], ...] = ()

# child -> its direct parents.
_PARENTS: dict[str, set[str]] = {}
for _child, _parent in tuple(EDGES) + EXTRA_EDGES:
    _PARENTS.setdefault(_child, set()).add(_parent)


def _suffix_parent(mime: str) -> str | None:
    base = mime.split("+", 1)
    if len(base) != 2:
        return None
    parent = SUFFIX_PARENTS.get(base[1])
    # "application/xml" has suffix "xml" but is its own suffix-root: no self-edge.
    return parent if parent and parent != mime else None


@lru_cache(maxsize=None)
def ancestors(mime: str) -> frozenset[str]:
    """All strictly-less-specific types `mime` is a (transitive) subtype of."""
    seen: set[str] = set()
    stack = list(_PARENTS.get(mime, ()))
    sp = _suffix_parent(mime)
    if sp is not None:
        stack.append(sp)
    while stack:
        p = stack.pop()
        if p in seen or p == mime:
            continue
        seen.add(p)
        stack.extend(_PARENTS.get(p, ()))
        psp = _suffix_parent(p)
        if psp is not None:
            stack.append(psp)
    return frozenset(seen)


def is_supertype(a: str, b: str) -> bool:
    """True if `a` is a strictly less-specific (ancestor) answer than `b`."""
    return a != b and a in ancestors(b)


def is_subtype(a: str, b: str) -> bool:
    """True if `a` is a strictly more-specific (descendant) answer than `b`."""
    return a != b and b in ancestors(a)


def compatible(a: str, b: str) -> bool:
    """True if `a` and `b` lie on one chain: equal, or one refines the other."""
    return a == b or is_supertype(a, b) or is_subtype(a, b)


def depth(mime: str) -> int:
    """How specific `mime` is: number of ancestors (0 = a top-level type)."""
    return len(ancestors(mime))


def most_specific(mimes: list[str]) -> str | None:
    """The single most-specific type if `mimes` all lie on ONE chain, else None.

    Returns the member that every other member is an ancestor of (or equals).
    `None` signals a genuine, cross-chain disagreement -- not a specificity gap.
    """
    if not mimes:
        return None
    uniq = set(mimes)
    for cand in uniq:
        others = uniq - {cand}
        if all(compatible(cand, o) and not is_supertype(cand, o) for o in others):
            return cand
    return None
