# spot2yt

Suite modular y reanudable para migrar playlists entre Spotify, YouTube Music y Deezer.

## Modulos incluidos
- spot2yt.py + youtube_oauth.py + run_clean.sh: Spotify ZIP -> YouTube Music
- yt2spot.py + spotify_web.py: Google Takeout ZIP -> Spotify (cookie sp_dc)
- to_deezer.py + deezer_web.py: Spotify ZIP, Takeout ZIP o CSV -> Deezer (cookie arl)

## Uso rapido
```bash
./run_clean.sh mi_spotify.zip --select
python3 yt2spot.py takeout.zip --select
python3 to_deezer.py mi_spotify.zip --select
```
