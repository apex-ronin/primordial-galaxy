#!/usr/bin/env python3
"""Public-safe guard for primordial-galaxy's public mirror.

Fails if the checked-out tree contains any path that belongs to the
private commercial layer (Heartland/entity_procurement, the validated
antibody library, etc). Run by
.github/workflows/public-safe-guard.yml on every PR/push targeting
main, but only inside apex-ronin/counterclause (see that
workflow's `if:` condition) — the jsnnlsn-prog private mirror is
exempt and keeps carrying the full commercial layer.

This checks path existence and private-code content markers in the
checked-out tree, so it catches forbidden content regardless of which
commit in a PR introduced it.
"""
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# Paths that must never exist in this repo's tree. Add to this list as
# more private-commercial-layer files are identified — exact repo-relative
# paths, or directory prefixes (checked with a leading-segment match).
FORBIDDEN_PATHS = [
    "observatory/entity_procurement.py",
    "scripts/set_mirror_secrets.ps1",
]

# Content markers: strings that only appear in private-commercial-layer
# (Heartland) code. A path check can't see Heartland pieces that live inside
# otherwise-public files (the /heartland routes in observatory/server.py, the
# entity_procurement / outreach_review tables in observatory/db.py) or in a
# copied file under a new name, so any tracked file containing one of these
# fails the check. Exact, case-sensitive substrings. Keep them specific to code
# (SQL, defs, route strings, imports) so prose that merely names Heartland in
# docs still passes. Add to this list as more private code is identified.
# (2026-12-15; closes the gap noted in the 2026-09-07 review.)
FORBIDDEN_MARKERS = [
    "CREATE TABLE IF NOT EXISTS entity_procurement",
    "CREATE TABLE IF NOT EXISTS outreach_review",
    "FROM entity_procurement",
    "UPDATE entity_procurement",
    "INTO entity_procurement",
    "def entity_procurement_stats",
    "def _render_heartland",
    '"/heartland',
    "from .entity_procurement import",
]

# Files that hold the marker list itself and so must not be scanned for it.
MARKER_EXEMPT_PATHS = [
    ".github/scripts/check_public_safe.py",
]


def is_forbidden(rel_path: str) -> bool:
    parts = Path(rel_path).parts
    for forbidden in FORBIDDEN_PATHS:
        forbidden_parts = Path(forbidden).parts
        if parts[: len(forbidden_parts)] == forbidden_parts:
            return True
    return False


def _tracked_files() -> list[str]:
    try:
        out = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "ls-files", "-z"],
            check=True, capture_output=True,
        ).stdout
        return [f for f in out.decode("utf-8", "surrogateescape").split("\0") if f]
    except (OSError, subprocess.CalledProcessError):
        return [
            p.relative_to(REPO_ROOT).as_posix()
            for p in REPO_ROOT.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(REPO_ROOT).parts
        ]


def marker_hits() -> list[tuple[str, str]]:
    hits = []
    for rel in _tracked_files():
        if rel in MARKER_EXEMPT_PATHS:
            continue
        try:
            data = (REPO_ROOT / rel).read_bytes()
        except OSError:
            continue
        if b"\0" in data[:8192]:
            continue  # binary
        text = data.decode("utf-8", "replace")
        for marker in FORBIDDEN_MARKERS:
            if marker in text:
                hits.append((rel, marker))
    return hits


def main() -> int:
    failures = [p for p in FORBIDDEN_PATHS if (REPO_ROOT / p).exists()]
    markers = marker_hits()

    if failures or markers:
        print("PUBLIC-SAFE GUARD FAILED — this content cannot reach the public repo:\n")
        for f in failures:
            print(f"  - {f}")
        for rel, marker in markers:
            print(f"  - {rel}: contains private marker {marker!r}")
        print(
            "\nIf this is genuinely public-safe now, remove it from "
            "FORBIDDEN_PATHS or FORBIDDEN_MARKERS in "
            ".github/scripts/check_public_safe.py. "
            "Otherwise, keep this change on the jsnnlsn-prog private "
            "mirror only."
        )
        return 1

    print("Public-safe guard passed — no forbidden paths or markers present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
