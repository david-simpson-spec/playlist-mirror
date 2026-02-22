from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from mutagen import File as MutagenFile


SUPPORTED_EXTS = {".mp3", ".flac", ".m4a", ".mp4", ".aac", ".ogg", ".wav"}


@dataclass(frozen=True)
class LibraryTrack:
    path: str
    ext: str
    artist: str
    title: str
    album: Optional[str]
    duration_ms: int


def _safe_str(x: object) -> str:
    if x is None:
        return ""
    return str(x).strip()


def _first_tag(tags: dict, *keys: str) -> str:
    """Return first value from any of the given tag keys."""
    for k in keys:
        v = tags.get(k)
        if v is None:
            continue
        # mutagen often returns list-like
        if isinstance(v, (list, tuple)) and v:
            return _safe_str(v[0])
        return _safe_str(v)
    return ""


def _parse_filename_fallback(p: Path) -> tuple[str, str]:
    """
    Try: 'Artist - Title.ext' else title = stem.
    """
    stem = p.stem
    if " - " in stem:
        a, t = stem.split(" - ", 1)
        return a.strip(), t.strip()
    return "", stem.strip()


def _duration_ms(mut) -> int:
    try:
        length = getattr(mut.info, "length", 0) or 0
        return int(round(float(length) * 1000))
    except Exception:
        return 0


def scan_library(root: str) -> list[LibraryTrack]:
    root_path = Path(root).expanduser().resolve()
    tracks: list[LibraryTrack] = []

    for p in root_path.rglob("*"):
        if not p.is_file():
            continue
        ext = p.suffix.lower()
        if ext not in SUPPORTED_EXTS:
            continue

        artist = ""
        title = ""
        album: Optional[str] = None
        duration_ms = 0

        try:
            mut = MutagenFile(p, easy=True)
            if mut and getattr(mut, "tags", None):
                tags = mut.tags or {}
                artist = _first_tag(tags, "artist", "albumartist")
                title = _first_tag(tags, "title")
                album_val = _first_tag(tags, "album")
                album = album_val or None
                duration_ms = _duration_ms(mut)
        except Exception:
            # ignore tag read errors and fallback
            pass

        if not title or not artist:
            fa, ft = _parse_filename_fallback(p)
            if not artist:
                artist = fa or "Unknown Artist"
            if not title:
                title = ft or "Unknown Title"

        if not artist:
            artist = "Unknown Artist"
        if not title:
            title = "Unknown Title"

        tracks.append(
            LibraryTrack(
                path=str(p),
                ext=ext.lstrip("."),
                artist=artist,
                title=title,
                album=album,
                duration_ms=duration_ms,
            )
        )

    return tracks
