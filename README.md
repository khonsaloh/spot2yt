# spot2yt

Suite ligera en Python para migrar, respaldar y gestionar playlists desde el **archivo `.zip` de exportacion oficial de Spotify** hacia **YouTube Music** (via `ytmusicapi`), optimizada para **Termux (Android)** y **Linux**.

## Caracteristicas principales
- **Lectura directa del `.zip` de Spotify**: procesa `Playlist*.json` y `YourLibrary.json` (*Tus Me Gusta* y artistas seguidos) sin descomprimir previamente y sin limites de 100 canciones.
- **Busqueda inteligente y rapida**: consulta unificada en YouTube Music priorizando canciones oficiales (`resultType == song`), evitando remixes, directos o versiones alteradas y usando 5 hilos concurrentes.
- **Cache persistente y escritura atomica**: guarda resultados en `cache_busquedas.json` mediante operaciones atomicas (`os.replace`) con bloqueo seguro entre hilos (*thread-safe*) para evitar corrupciones ante cortes de red o cierre de terminal.
- **Reanudacion sin duplicados y lotes seguros**: detecta canciones ya presentes en playlists existentes y sube en bloques de 50 canciones con reintentos automaticos y respaldo individual.
- **Flujo CSV editable**: permite exportar todas las playlists a un unico CSV (`-e`) o a archivos CSV individuales (`-d`), editar manualmente los `video_id` de canciones dificiles e importar directamente (`-i`).
- **Seleccion interactiva y simulacion**: filtra por nombre (`-o`), elige playlists por indice (`-s`) o previsualiza el contenido sin modificar tu cuenta (`--dry-run`).

## Requisitos e instalacion
```bash
pip install ytmusicapi
ytmusicapi browser
```

## Uso rapido
- **Migrar eligiendo playlists interactivamente:**
  ```bash
  python3 src/spot2yt.py my_spotify_data.zip -s
  ```
- **Listar playlists del ZIP sin subir nada (simulacion):**
  ```bash
  python3 src/spot2yt.py my_spotify_data.zip --dry-run
  ```
- **Exportar a CSV editable y volver a importar:**
  ```bash
  python3 src/spot2yt.py my_spotify_data.zip -e export.csv
  python3 src/spot2yt.py -i export.csv
  ```
