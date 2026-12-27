# spot2yt

Suite modular, ligera y reanudable para migrar playlists entre **Spotify**, **YouTube Music** y **Deezer** sin depender de APIs restringidas ni servicios de pago.

## Arquitectura modular
- **spot2yt.py + youtube_oauth.py + run_clean.sh**: Spotify ZIP / CSV -> YouTube Music (busquedas paralelas en 4 hilos en modo Browser, respaldo OAuth oficial y entorno temporal limpio en `/tmp`).
- **yt2spot.py + spotify_web.py**: Google Takeout ZIP -> Spotify (cero dependencias externas, usa cookie `sp_dc`).
- **to_deezer.py + deezer_web.py**: Spotify ZIP, Google Takeout ZIP o CSV -> Deezer (cero dependencias externas, usa cookie `arl`).

## Caracteristicas principales
- **Lectura directa de archivos ZIP** sin descomprimir (`Playlist*.json` / `YourLibrary.json` de Spotify y CSVs de Google Takeout).
- **Precision en coincidencias**: limpieza de ruido (*Remastered*, *feat.*, *Radio Edit*), normalizacion Unicode (`NFKD`) y penalizacion de *covers*, *karaokes*, *remixes* y *live*.
- **Rapido y reanudable**: busquedas concurrentes con `threading.Lock`, cache local persistente y subida en bloques sin duplicar canciones.
- **Soporte CSV puente**: exporta todo a un CSV (`-e`), a una carpeta con un CSV por playlist (`-d`) o importa desde un CSV editado (`-i`).

## Autenticacion por servicio
1. **YouTube Music (`spot2yt.py`)**:
   - **Modo Browser (recomendado, sin limite diario)**: copia las cabeceras `Request Headers` de una peticion `/browse` en `youtube.com` (`F12 -> Red`) y elige `[2] Browser` al ejecutar por primera vez (genera `browser.json`).
   - **Modo OAuth oficial (~100 busquedas nuevas/dia)**: guarda tu JSON de Google Cloud Console como `client_secret.json` y elige `[1] OAuth` (genera `oauth.json`).
2. **Spotify (`yt2spot.py`)**: copia el valor de la cookie `sp_dc` desde `spotify.com` (`F12 -> Almacenamiento/Aplicacion -> Cookies`) cuando te lo pida el script (genera `sp_dc.txt`).
3. **Deezer (`to_deezer.py`)**: copia el valor de la cookie `arl` desde `deezer.com` cuando te lo pida el script (genera `arl.txt`).

## Uso rapido
```bash
# 1. Spotify -> YouTube Music
chmod +x run_clean.sh spot2yt.py
./run_clean.sh mi_spotify_data.zip -l          # Listar playlists sin subir nada
./run_clean.sh mi_spotify_data.zip -s          # Elegir listas por numero
./run_clean.sh mi_spotify_data.zip             # Migrar todas las listas

# 2. YouTube Music (Google Takeout ZIP) -> Spotify
python3 yt2spot.py takeout.zip -s

# 3. Spotify ZIP / Takeout ZIP / CSV -> Deezer
python3 to_deezer.py mi_spotify_data.zip -s
```

## Parametros de linea de comandos
- `-l`, `--list`, `--dry-run`: inspecciona las playlists y canciones sin modificar ningun servicio
- `-s`, `--select`: menu numerado interactivo para elegir que playlists migrar
- `-o`, `--only TEXTO`: filtra playlists cuyo nombre contenga `TEXTO`
- `-a`, `--auth ARCHIVO`: ruta personalizada para credenciales o cookie
- `-c`, `--cache ARCHIVO`: ruta personalizada para la cache local de busquedas
- `-m`, `--missing ARCHIVO`: fichero donde guardar canciones no encontradas
- `-g`, `--log ARCHIVO`: fichero de registro detallado
- `-e`, `--export-csv ARCHIVO.csv`: exporta todo el ZIP a un CSV editable (`spot2yt.py`)
- `-d`, `--export-dir CARPETA`: exporta un CSV individual por playlist (`spot2yt.py`)
- `-i`, `--import-csv ARCHIVO.csv`: migra desde un CSV editado (`spot2yt.py`)
