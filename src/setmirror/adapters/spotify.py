from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
import os
import time

import spotipy
from spotipy.oauth2 import SpotifyOAuth
from spotipy.exceptions import SpotifyException


@dataclass(frozen=True)
class SpotifyTrack:
    artist: str
    title: str
    album: Optional[str]
    duration_ms: int
    spotify_id: Optional[str]
    bpm: Optional[float] = None
    energy: Optional[float] = None


def _playlist_id_from_url(url: str) -> str:
    url = url.strip().strip("<>").strip()
    if url.startswith("spotify:playlist:"):
        return url.split(":")[-1]
    if "open.spotify.com/playlist/" in url:
        return url.split("open.spotify.com/playlist/")[1].split("?")[0]
    return url


def _sleep_countdown(seconds: int) -> None:
    # simple countdown so it doesn't look "dead"
    for remaining in range(seconds, 0, -1):
        print(f"\rRate limited. Sleeping… {remaining:4d}s", end="", flush=True)
        time.sleep(1)
    print("\rContinuing…                     ")


def _spotify_call(fn, *args, **kwargs):
    # auto-retry on 429 (rate limit)
    while True:
        try:
            return fn(*args, **kwargs)
        except SpotifyException as e:
            if e.http_status == 429:
                retry_after = 5
                # Spotipy usually puts Retry-After in headers
                try:
                    retry_after = int(getattr(e, "headers", {}).get("Retry-After", retry_after))
                except Exception:
                    pass
                _sleep_countdown(retry_after)
                continue
            raise


def _spotify_client() -> spotipy.Spotify:
    client_id = os.getenv("SPOTIPY_CLIENT_ID")
    client_secret = os.getenv("SPOTIPY_CLIENT_SECRET")
    redirect_uri = os.getenv("SPOTIPY_REDIRECT_URI")

    if not client_id or not client_secret or not redirect_uri:
        raise RuntimeError(
            "Missing env vars. Need SPOTIPY_CLIENT_ID, SPOTIPY_CLIENT_SECRET, SPOTIPY_REDIRECT_URI"
        )

    scope = "playlist-read-private playlist-read-collaborative user-read-private"

    auth = SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=scope,
        cache_path=".cache-setmirror",
        open_browser=True,
    )
    sp = spotipy.Spotify(auth_manager=auth)
    return sp


def _add_audio_features(sp: spotipy.Spotify, tracks: list[SpotifyTrack]) -> list[SpotifyTrack]:
    ids = [t.spotify_id for t in tracks if t.spotify_id]
    if not ids:
        return tracks

    by_id: dict[str, tuple[Optional[float], Optional[float]]] = {}

    # audio_features supports up to 100 IDs per call
    for i in range(0, len(ids), 100):
        chunk = ids[i : i + 100]
        try:
            feats = _spotify_call(sp.audio_features, chunk) or []
        except SpotifyException as e:
            # If Spotify blocks features or rate-limits hard, we degrade gracefully
            print(f"[warn] audio_features failed ({e.http_status}). Continuing without BPM/Energy for this chunk.")
            continue

        for f in feats:
            if not f:
                continue
            tid = f.get("id")
            if not tid:
                continue
            by_id[tid] = (f.get("tempo"), f.get("energy"))

    enriched: list[SpotifyTrack] = []
    for t in tracks:
        if t.spotify_id and t.spotify_id in by_id:
            bpm, energy = by_id[t.spotify_id]
            enriched.append(
                SpotifyTrack(
                    artist=t.artist,
                    title=t.title,
                    album=t.album,
                    duration_ms=t.duration_ms,
                    spotify_id=t.spotify_id,
                    bpm=bpm,
                    energy=energy,
                )
            )
        else:
            enriched.append(t)

    return enriched


def fetch_playlist_tracks(
    playlist_url_or_id: str,
    with_audio_features: bool = False,
    market: Optional[str] = None,
) -> list[SpotifyTrack]:
    sp = _spotify_client()
    playlist_id = _playlist_id_from_url(playlist_url_or_id)

    tracks: list[SpotifyTrack] = []
    limit = 100
    offset = 0

    while True:
        try:
            # Preferred: official endpoint Spotipy wraps
            results = _spotify_call(
                sp.playlist_items,
                playlist_id,
                additional_types=("track",),
                fields="items(track(id,name,artists(name),album(name),duration_ms)),next",
                limit=limit,
                offset=offset,
                market=market,
            )
            items = results.get("items") or []

            def extract_track(obj):
                return (obj or {}).get("track")

        except SpotifyException as e:
            if e.http_status != 403:
                raise

            # Fallback: /playlists/{id}/items (works even when /tracks is blocked)
            results = _spotify_call(
                sp._get,
                f"playlists/{playlist_id}/items",
                limit=limit,
                offset=offset,
                market=market,
            )
            items = results.get("items") or []

            def extract_track(obj):
                return (obj or {}).get("item")

        for it in items:
            t = extract_track(it)
            if not t:
                continue

            artists = t.get("artists") or []
            artist = artists[0].get("name") if artists else "Unknown Artist"
            title = t.get("name") or "Unknown Title"
            album = (t.get("album") or {}).get("name")
            duration_ms = int(t.get("duration_ms") or 0)
            spotify_id = t.get("id")

            tracks.append(
                SpotifyTrack(
                    artist=artist,
                    title=title,
                    album=album,
                    duration_ms=duration_ms,
                    spotify_id=spotify_id,
                )
            )

        if not results.get("next"):
            break

        offset += limit

    if with_audio_features:
        tracks = _add_audio_features(sp, tracks)

    return tracks
