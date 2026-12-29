# spot2yt — Suite de migracion de playlists

Coleccion de herramientas en Python para migrar, respaldar y convertir playlists entre **Spotify**, **YouTube Music** y **Deezer**, diseñada para funcionar de forma ligera y sin dependencias pesadas en **Termux (Android)** y **Linux**.

## Estructura de la suite (`src/`)
- **`src/spot2yt.py`**: migra playlists y *Tus Me Gusta* desde el **archivo `.zip` de exportacion oficial de Spotify** hacia **YouTube Music** (`ytmusicapi`), con busqueda inteligente, hilos concurrentes, cache atomico (`os.replace`), reanudacion sin duplicados y exportacion/importacion CSV.
- **`src/yt2spot.py`**: migracion inversa desde **YouTube Music** hacia **Spotify**.
- **`src/spotify_web.py`**: extraccion directa de playlists publicas de **Spotify** via web sin necesidad de exportar el ZIP.
- **`src/to_deezer.py`**: exporta o migra playlists hacia **Deezer**.
- **`src/deezer_web.py`**: extraccion de playlists desde **Deezer**.
- **`run_clean.sh`**: script auxiliar de limpieza y ejecucion rapida.

## Requisitos e instalacion
```bash
pip install -r requirements.txt
ytmusicapi browser
```

## Uso rapido (`spot2yt.py`)
- **Migrar eligiendo playlists interactivamente desde el ZIP de Spotify:**
  ```bash
  python3 src/spot2yt.py my_spotify_data.zip -s
  ```
- **Simular sin modificar tu biblioteca (`--dry-run`):**
  ```bash
  python3 src/spot2yt.py my_spotify_data.zip --dry-run
  ```
- **Exportar a CSV editable y volver a importar:**
  ```bash
  python3 src/spot2yt.py my_spotify_data.zip -e export.csv
  python3 src/spot2yt.py -i export.csv
  ```
