# spot2yt

Migrador ligero, modular y reanudable para transferir tus playlists y canciones guardadas desde el archivo ZIP oficial de Spotify hacia YouTube Music.

## Estructura del proyecto

- spot2yt.py: nucleo principal (lectura de ZIP/CSV, scoring anti-covers/remixes, selector interactivo y barra de progreso).
- youtube_oauth.py: cliente REST modular para YouTube Data API v3 con reintentos ante HTTP 409 y parada limpia ante cuota agotada (HTTP 429).
- run_clean.sh: lanzador limpio que crea un entorno virtual temporal en /tmp y borra todas las dependencias al finalizar.

## Caracteristicas

- Lectura directa del ZIP de Spotify (Playlist*.json y YourLibrary.json) sin descomprimir.
- Seleccion inteligente (Top 3): penaliza versiones live, remix, karaoke, cover o slowed.
- Reanudable y sin duplicados: guarda cache local (cache_busquedas.json) y sube en lotes de 50 canciones.
- Barra de progreso en tiempo real y registro detallado en spot2yt.log y no_encontradas.txt.
- Soporte CSV editable (--export-csv, --export-dir, --import-csv).

## Metodos de autenticacion

Al ejecutar por primera vez sin credenciales guardadas, run_clean.sh permite elegir entre dos metodos:

### Opcion 1: Browser (cabeceras web - recomendado para listas grandes sin limite diario)
Usa tu sesion web de YouTube Music sin limite de 100 busquedas diarias y dura meses:

1. Abre youtube.com en Firefox o Chrome (en PC) con tu sesion iniciada.
2. Pulsa F12, entra en la pestana Red (Network) y recarga la pagina (F5).
3. Filtra por /browse, haz clic derecho en una peticion -> Copiar -> Copiar cabeceras de la solicitud.
4. Ejecuta ./run_clean.sh mi_spotify_data.zip --select, elige [2] Browser, pega las cabeceras y pulsa Ctrl+D (guarda browser.json).

### Opcion 2: OAuth oficial (client_secret.json - hasta ~100 busquedas nuevas al dia)
Ideal para migrar listas pequenas desde el movil sin abrir el inspector de red:

1. Crea un proyecto en Google Cloud Console y habilita YouTube Data API v3 (puedes automatizar estos dos pasos con gcloud):
```bash
gcloud projects create spot2yt-mig --name="spot2yt"
gcloud config set project spot2yt-mig
gcloud services enable googleapis.com
```
2. En la web de Google Cloud Console -> Pantalla de consentimiento de OAuth, configurala como Externo y anade tu correo en Usuarios de prueba.
3. En Credenciales -> Crear credenciales -> ID de cliente de OAuth (tipo TV y dispositivos de entrada limitados), descarga el JSON y guardalo como client_secret.json en la carpeta del proyecto.
4. Ejecuta ./run_clean.sh mi_spotify_data.zip --select, elige [1] OAuth y autoriza el codigo en google.com (guarda oauth.json).

## Uso rapido

1. Dar permisos e inspeccionar el ZIP sin subir nada:
```bash
chmod +x run_clean.sh spot2yt.py
./run_clean.sh mi_spotify_data.zip --list
```

2. Elegir playlists por numero o migrar todo:
```bash
./run_clean.sh mi_spotify_data.zip --select
./run_clean.sh mi_spotify_data.zip
```

## Opciones de linea de comandos

- --list / --dry-run: muestra las playlists y canciones del ZIP sin modificar YouTube Music
- --select: menu numerado interactivo para elegir que playlists subir
- --only TEXTO: filtra playlists cuyo nombre contenga TEXTO
- --export-csv ARCHIVO.csv: exporta todo el ZIP a un CSV editable
- --export-dir CARPETA: genera un archivo CSV individual por cada playlist
- --import-csv ARCHIVO.csv: sube canciones desde un CSV (admite columna video_id manual)
- --auth ARCHIVO: fichero de credenciales (oauth.json o browser.json)
- --cache / --missing / --log: rutas personalizadas para cache, no encontradas y registro
