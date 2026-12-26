# spot2yt

Migrador ligero y reanudable del ZIP de Spotify a YouTube Music.

## Uso rapido

1. Permisos e inspeccion:
```bash
chmod +x run_clean.sh spot2yt.py
./run_clean.sh mi_spotify.zip --dry-run
```

2. Elegir listas o migrar todo (pide cabeceras de youtube.com la primera vez):
```bash
./run_clean.sh mi_spotify.zip --select
./run_clean.sh mi_spotify.zip
```

## Opciones clave

- `--select`: menu numerado de playlists
- `--only TEXTO`: filtra listas por nombre
- `--export-csv ARCHIVO.csv` / `--export-dir CARPETA`: respaldo CSV
- `--import-csv ARCHIVO.csv`: sube desde CSV editado
- `--auth browser.json`: sesion local de navegador
