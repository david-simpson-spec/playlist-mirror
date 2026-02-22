# SetMirror

Mirror Spotify playlists into DJ-ready metadata (CSV format).

## Features
- Fetch playlist tracks via Spotify API
- Graceful handling of rate limits (429)
- Fallback when playlist endpoints return 403
- Optional BPM/Energy enrichment
- CSV export for DJ workflows

## Usage

```bash
setmirror spotify fetch --playlist <playlist_url_or_id> --out reports/tracks.csv

setmirror spotify fetch --playlist <id> --bpm
