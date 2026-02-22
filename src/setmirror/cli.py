from __future__ import annotations

from pathlib import Path
import csv

import typer
from rich import print
from rich.table import Table
from dotenv import load_dotenv

from setmirror.adapters.spotify import fetch_playlist_tracks

load_dotenv()  # loads .env from project root when run from there

app = typer.Typer(no_args_is_help=True)


@app.callback()
def cli() -> None:
    """SetMirror: Mirror Spotify playlists into offline DJ-ready crates (metadata-only)."""
    pass


@app.command()
def hello() -> None:
    """Sanity check command."""
    print("[bold green]SetMirror is alive[/bold green] 🎚️")


spotify_app = typer.Typer(no_args_is_help=True)
app.add_typer(spotify_app, name="spotify")


@spotify_app.command("whoami")
def spotify_whoami() -> None:
    """Show the Spotify account you authenticated as."""
    import os
    import spotipy
    from spotipy.oauth2 import SpotifyOAuth

    auth = SpotifyOAuth(
        client_id=os.getenv("SPOTIPY_CLIENT_ID"),
        client_secret=os.getenv("SPOTIPY_CLIENT_SECRET"),
        redirect_uri=os.getenv("SPOTIPY_REDIRECT_URI"),
        scope="user-read-private playlist-read-private playlist-read-collaborative",
        open_browser=True,
        cache_path=".cache-setmirror",
    )
    sp = spotipy.Spotify(auth_manager=auth)
    me = sp.current_user()
    print(f"[bold green]Logged in as:[/bold green] {me.get('display_name')} (id: {me.get('id')})")


@spotify_app.command("fetch")
def spotify_fetch(
    playlist: str = typer.Option(..., "--playlist", "-p"),
    out: str = typer.Option("reports/spotify_tracks.csv", "--out"),
    bpm: bool = typer.Option(False, "--bpm", help="Enrich rows with BPM/Energy using Spotify audio-features."),
    market: str = typer.Option("GB", "--market"),
) -> None:
    """Fetch tracks from a Spotify playlist and export to CSV."""
    tracks = fetch_playlist_tracks(playlist, with_audio_features=bpm, market=market)

    table = Table(title=f"Spotify playlist tracks ({len(tracks)})")
    table.add_column("#", justify="right")
    table.add_column("Artist")
    table.add_column("Title")
    table.add_column("Album")
    table.add_column("Duration (s)", justify="right")

    if bpm:
        table.add_column("BPM", justify="right")
        table.add_column("Energy", justify="right")

    for i, t in enumerate(tracks, start=1):
        row = [
            str(i),
            t.artist,
            t.title,
            t.album or "",
            str(round(t.duration_ms / 1000)),
        ]
        if bpm:
            row += [
                "" if t.bpm is None else f"{t.bpm:.1f}",
                "" if t.energy is None else f"{t.energy:.3f}",
            ]
        table.add_row(*row)

    print(table)

    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        headers = ["artist", "title", "album", "duration_ms", "spotify_id"]
        if bpm:
            headers += ["bpm", "energy"]
        w.writerow(headers)

        for t in tracks:
            row = [t.artist, t.title, t.album or "", t.duration_ms, t.spotify_id or ""]
            if bpm:
                row += ["" if t.bpm is None else t.bpm, "" if t.energy is None else t.energy]
            w.writerow(row)

    print(f"[bold cyan]Wrote:[/bold cyan] {out}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
