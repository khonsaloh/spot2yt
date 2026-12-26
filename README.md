# spot2yt

Migrador ligero, privado y reanudable para pasar tus playlists y canciones guardadas desde el archivo ZIP oficial de Spotify hacia YouTube Music, sin depender de cuotas diarias ni APIs de pago.

## Caracteristicas

- Lectura directa del ZIP de Spotify (Playlist*.json y YourLibrary.json) sin descomprimir.
- Seleccion inteligente (Top 3): penaliza versiones live, remix, karaoke, cover o slowed.
- Reanudable y sin duplicados: guarda cache local y sube en lotes de 50 canciones.
- Barra de progreso en tiempo real y registro detallado en spot2yt.log y no_encontradas.txt.
- Soporte CSV editable (--export-csv, --export-dir, --import-csv).
- Ejecucion limpia mediante run_clean.sh usando un entorno virtual temporal en /tmp.

## Autenticacion unica (browser.json)

Al lanzar la migracion por primera vez, el script pide las cabeceras de tu sesion web para generar browser.json (valido durante meses sin caducar a los 7 dias):

1. Abre youtube.com en Firefox o Chrome con tu sesion iniciada.
2. Pulsa F12, ve a la pestana Red (Network) y recarga la pagina (F5).
3. Filtra por /browse, haz clic derecho en una peticion -> Copiar -> Copiar cabeceras de la solicitud.
4. Pegalas en la terminal cuando te lo pida el script y pulsa Ctrl+D (o Enter dos veces).

## Uso rapido

1. Permisos e inspeccion previa:
```bash
chmod +x run_clean.sh spot2yt.py
./run_clean.sh mi_spotify_data.zip --dry-run
```

2. Elegir listas por numero o migrar todo:
```bash
./run_clean.sh mi_spotify_data.zip --select
./run_clean.sh mi_spotify_data.zip
```

## Opciones de linea de comandos

- --select: menu numerado para elegir playlists concretas
- --only TEXTO: filtra playlists cuyo nombre contenga TEXTO
- --dry-run: inspecciona el ZIP sin modificar YouTube Music
- --export-csv ARCHIVO.csv: exporta todo el ZIP a un CSV editable
- --export-dir CARPETA: genera un archivo CSV individual por cada playlist
- --import-csv ARCHIVO.csv: sube canciones desde un CSV (permite fijar video_id manual)
- --auth ARCHIVO: fichero de credenciales (browser.json u oauth.json)
- --cache / --missing / --log: rutas personalizadas para cache, fallos y registro
