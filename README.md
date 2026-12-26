# spot2yt

Migrador ligero, privado y reanudable para transferir tus playlists y canciones guardadas desde el **archivo ZIP oficial de datos de Spotify** hacia **YouTube Music**, sin depender de la API restringida de Spotify ni de cuotas diarias de Google Cloud.

## Caracteristicas principales
- **Lectura directa del ZIP de Spotify:** Procesa `Playlist*.json` y `YourLibrary.json` (*Tus Me Gusta*) directamente desde el `.zip` sin descomprimirlo manualmente.
- **Seleccion inteligente anti-covers/remixes:** Evalua los 3 primeros resultados de YouTube Music puntuando coincidencia de titulo y artista, y penalizando versiones *karaoke*, *remix*, *live*, *cover* o *slowed* si la cancion original no lo era.
- **Reanudable y 100 % libre de duplicados:** Comprueba las canciones ya presentes en cada playlist antes de subir, bloquea repetidos (`duplicates=False`) y guarda cache local (`cache_busquedas.json`) en bloques de 50 canciones.
- **Soporte CSV editable (`--export-csv` / `--import-csv`):** Permite exportar todas tus listas a un CSV limpio o asignar manualmente un `video_id` concreto de YouTube antes de subirlo.
- **Barra de progreso y registro (`spot2yt.log`):** Muestra el progreso en tiempo real en terminal y guarda un registro detallado junto con `no_encontradas.txt`.
- **Ejecucion limpia sin huella en el sistema (`run_clean.sh`):** Crea un entorno virtual temporal en `/tmp` y lo borra al finalizar.

## Uso rapido (sin ensuciar el sistema)

1. Da permisos de ejecucion a los scripts:
```bash
chmod +x run_clean.sh spot2yt.py
```

2. **Inspeccionar el ZIP** sin modificar nada en YouTube Music (`--dry-run`):
```bash
./run_clean.sh mi_spotify_data.zip --dry-run
```

3. **Ejecutar la migracion completa**:
```bash
./run_clean.sh mi_spotify_data.zip
```

4. **Migrar unicamente una playlist concreta** (`--only`):
```bash
./run_clean.sh mi_spotify_data.zip --only "Rock"
```

## Flujo avanzado con CSV (respaldo o edicion manual)

1. **Exportar el ZIP a CSV** (sin subir nada):
```bash
python3 spot2yt.py mi_spotify_data.zip --export-csv mis_listas.csv
```

2. **Importar desde el CSV** a YouTube Music (solo añadira las canciones que aun no esten en tus listas):
```bash
python3 spot2yt.py --import-csv mis_listas.csv
```

## Opciones de linea de comandos (`spot2yt.py`)

| Opcion | Descripcion |
| :--- | :--- |
| `zip_file` | Ruta al archivo `.zip` exportado desde Spotify |
| `--dry-run` | Muestra las playlists y canciones detectadas sin conectar con YouTube Music |
| `--only TEXTO` | Filtra y migra solo las playlists cuyo titulo contenga `TEXTO` |
| `--export-csv ARCHIVO` | Exporta todas las listas del ZIP a un archivo CSV editable |
| `--import-csv ARCHIVO` | Migra las playlists desde un CSV previamente exportado o editado |
| `--auth ARCHIVO` | Ruta al archivo de credenciales OAuth (por defecto: `oauth.json`) |
| `--cache ARCHIVO` | Archivo de cache de busquedas (por defecto: `cache_busquedas.json`) |
| `--missing ARCHIVO` | Archivo de canciones no encontradas (por defecto: `no_encontradas.txt`) |
| `--log ARCHIVO` | Archivo de registro de ejecucion (por defecto: `spot2yt.log`) |

## Privacidad y seguridad
El archivo `.gitignore` bloquea automaticamente credenciales (`oauth.json`), archivos `.zip` personales, caches locales y registros para evitar subir datos privados al repositorio.
