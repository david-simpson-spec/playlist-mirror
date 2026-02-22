from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote_plus


@dataclass(frozen=True)
class SourceLinks:
    query: str
    spotify_id: str
    bandcamp: str
    beatport: str
    amazon: str
    apple_music: str
    soundcloud: str
    youtube: str


def _q(artist: str, title: str) -> str:
    return f"{artist} {title}".strip()


def build_links(artist: str, title: str, spotify_id: str = "") -> SourceLinks:
    query = _q(artist, title)
    q = quote_plus(query)

    return SourceLinks(
        query=query,
        spotify_id=spotify_id or "",
        bandcamp=f"https://bandcamp.com/search?q={q}",
        beatport=f"https://www.beatport.com/search?q={q}",
        amazon=f"https://www.amazon.co.uk/s?k={q}&i=digital-music",
        apple_music=f"https://music.apple.com/search?term={q}",
        soundcloud=f"https://soundcloud.com/search?q={q}",
        youtube=f"https://www.youtube.com/results?search_query={q}",
    )
