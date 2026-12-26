# spot2yt

Migrador ligero, privado y reanudable para transferir tus playlists y canciones guardadas desde el **archivo ZIP oficial de datos de Spotify** hacia **YouTube Music**.

## Uso rápido
1. Inspeccionar el ZIP (sin modificar nada):
   ```bash
   chmod +x run_clean.sh spot2yt.py
   ./run_clean.sh mi_spotify_data.zip --dry-run
   ```
2. Ejecutar la migración completa:
   ```bash
   ./run_clean.sh mi_spotify_data.zip
   ```
