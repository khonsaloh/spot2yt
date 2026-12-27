# spot2yt

Suite modular bidireccional para migrar playlists entre Spotify y YouTube Music usando archivos ZIP oficiales sin depender de claves API restringidas de Spotify.

## Modulos incluidos

- spot2yt.py + youtube_oauth.py + run_clean.sh: Spotify ZIP -> YouTube Music (soporta Browser sin limite diario u OAuth oficial).
- yt2spot.py + spotify_web.py: Google Takeout ZIP -> Spotify (cero dependencias externas, usa cookie sp_dc).

## 1. Spotify -> YouTube Music (spot2yt)

```bash
./run_clean.sh mi_spotify_data.zip --list
./run_clean.sh mi_spotify_data.zip --select
```

## 2. YouTube Music -> Spotify (yt2spot)

1. Descarga tus listas en ZIP desde Google Takeout (YouTube y YouTube Music -> listas de reproduccion).
2. Obten el valor de la cookie sp_dc desde spotify.com (F12 -> Almacenamiento/Aplicacion -> Cookies).
3. Ejecuta:
```bash
python3 yt2spot.py takeout.zip --list
python3 yt2spot.py takeout.zip --select
```

## Opciones comunes

- --list / --dry-run: muestra playlists y canciones sin modificar nada
- --select: selector interactivo numerado
- --only TEXTO: filtra playlists por nombre
