# spot2yt

Suite modular, ligera, multihilo y reanudable para migrar playlists entre **Spotify**, **YouTube Music** y **Deezer** sin depender de APIs oficiales con cuotas restrictivas ni servicios de pago.

## Arquitectura modular
- **`run_clean.sh`**: unico lanzador POSIX `sh` con menu de ayuda instantaneo y entorno virtual efimero en `/tmp`.
- **`src/`**: modulos internos en Python:
  - **`src/spot2yt.py`**: Spotify ZIP / CSV -> YouTube Music (modo Browser sin limite diario, busquedas paralelas en **8 hilos**, lotes de **200 canciones** y entorno temporal efimero en `/tmp`).
  - **`src/yt2spot.py` + `src/spotify_web.py`**: Google Takeout ZIP -> Spotify (cero dependencias externas, usa cookie `sp_dc`).
  - **`src/to_deezer.py` + `src/deezer_web.py`**: Spotify ZIP, Google Takeout ZIP o CSV -> Deezer (cero dependencias externas, usa cookie `arl`).

## Caracteristicas principales
- **Sin cuotas de Google Cloud / YouTube API**: Opera directamente mediante sesion web (`browser.json`) a maxima velocidad (3.000 canciones en ~2 minutos).
- **Lectura directa de archivos ZIP** sin descomprimir (`Playlist*.json` / `YourLibrary.json` de Spotify y CSVs de Google Takeout).
- **Precision en coincidencias**: limpieza de ruido (*Remastered*, *feat.*, *Radio Edit*), normalizacion Unicode (`NFKD`) y penalizacion de *covers*, *karaokes*, *remixes* y *live*.
- **Rapido y reanudable**: busquedas concurrentes en 8 hilos con `threading.Lock`, cache local persistente cada 20 pistas y subida en bloques de 200 canciones sin duplicados.
- **Soporte CSV puente**: exporta todo a un CSV (`-e`), a una carpeta con un CSV por playlist (`-d`) o importa desde un CSV editado (`-i`).

## Autenticacion por servicio
1. **YouTube Music (`spot2yt.py`)**: al ejecutar `./run_clean.sh` por primera vez, pega las cabeceras `Request Headers` de una peticion `/browse` en `youtube.com` (`F12 -> Red`) para generar `browser.json` (sin limite diario).
2. **Spotify (`yt2spot.py`)**: copia el valor de la cookie `sp_dc` desde `spotify.com` (`F12 -> Almacenamiento/Aplicacion -> Cookies`) cuando te lo pida el script (genera `sp_dc.txt`).
3. **Deezer (`to_deezer.py`)**: copia el valor de la cookie `arl` desde `deezer.com` cuando te lo pida el script (genera `arl.txt`).

## Uso rapido
```bash
# 1. Spotify -> YouTube Music (8 hilos, sin limite diario)
chmod +x run_clean.sh
./run_clean.sh mi_spotify_data.zip -l          # Listar playlists sin subir nada
./run_clean.sh mi_spotify_data.zip -s          # Elegir listas por numero
./run_clean.sh mi_spotify_data.zip             # Migrar todas las listas

# 2. YouTube Music (Google Takeout ZIP) -> Spotify
./run_clean.sh yt2spot takeout.zip -s

# 3. Spotify ZIP / Takeout ZIP / CSV -> Deezer
./run_clean.sh deezer mi_spotify_data.zip -s
```

## Parametros de linea de comandos
- `-l`, `--list`, `--dry-run`: inspecciona las playlists y canciones sin modificar ningun servicio
- `-s`, `--select`: menu numerado interactivo para elegir que playlists migrar
- `-o`, `--only TEXTO`: filtra playlists cuyo nombre contenga `TEXTO`
- `-a`, `--auth ARCHIVO`: ruta personalizada para `browser.json` o cookie
- `-c`, `--cache ARCHIVO`: ruta personalizada para la cache local de busquedas
- `-m`, `--missing ARCHIVO`: fichero donde guardar canciones no encontradas
- `-g`, `--log ARCHIVO`: fichero de registro detallado
- `-e`, `--export-csv ARCHIVO.csv`: exporta todo el ZIP a un CSV editable (`spot2yt.py`)
- `-d`, `--export-dir CARPETA`: exporta un CSV individual por playlist (`spot2yt.py`)
- `-i`, `--import-csv ARCHIVO.csv`: migra desde un CSV editado (`spot2yt.py`)
