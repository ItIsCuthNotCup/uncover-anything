"""Cross-platform offline wordlist loader for Uncover Anything engines (Linux, macOS, Windows)."""

from __future__ import annotations

import gzip
from pathlib import Path
from typing import Iterator

BUNDLED_WORDLIST = Path(__file__).resolve().parent / "data" / "english_clean.txt.gz"


def resolve_wordlist(explicit: str | None = None) -> Path | None:
    """Resolve explicit wordlist, bundled clean ENABLE1 wordlist, or OS system dictionary."""
    candidates: list[Path] = []
    if explicit:
        p = Path(explicit).expanduser()
        if p.is_file():
            return p
    # Prefer bundled deterministic clean wordlist when explicit path is unset or missing
    candidates.extend([
        BUNDLED_WORDLIST,
        Path("/usr/share/dict/american-english"),
        Path("/usr/share/dict/words"),
    ])
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def iter_wordlist(path: Path) -> Iterator[str]:
    """Yield stripped lines from a plain text or .gz wordlist."""
    if path.suffix.lower() == ".gz":
        with gzip.open(path, "rt", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                yield line.strip()
    else:
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                yield line.strip()
