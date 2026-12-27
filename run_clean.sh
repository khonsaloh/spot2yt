#!/bin/sh

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

show_help() {
  cat << 'HELP'
Uso: ./run_clean.sh <modo> <archivo> [opciones]

Modos disponibles:
  spot2yt <spotify.zip> [opciones]      Spotify ZIP/CSV -> YouTube Music (usa venv temporal en /tmp)
  yt2spot <takeout.zip> [opciones]      Google Takeout ZIP -> Spotify (directo, sin dependencias)
  deezer  <zip_o_csv>   [opciones]      Spotify/Takeout ZIP o CSV -> Deezer (directo, sin dependencias)

Opciones comunes:
  -l, --dry-run    Simular y listar playlists sin modificar ningun servicio
  -s, --select     Menu numerado interactivo para elegir playlists
  -o, --only TXT   Filtrar playlists por nombre
  -h, --help       Mostrar esta ayuda (o la ayuda detallada de cada modo)

Ejemplos:
  ./run_clean.sh spot2yt mi_spotify.zip -s
  ./run_clean.sh yt2spot takeout.zip -s
  ./run_clean.sh deezer mi_spotify.zip -l
HELP
}

case "${1:-}" in
  ""|-h|--help)
    show_help
    exit 0
    ;;
  yt2spot)
    shift
    exec python3 "$SCRIPT_DIR/yt2spot.py" "$@"
    ;;
  deezer|to_deezer)
    shift
    exec python3 "$SCRIPT_DIR/to_deezer.py" "$@"
    ;;
  spot2yt)
    shift
    ;;
esac

if [ -z "$1" ] || [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
  exec python3 "$SCRIPT_DIR/spot2yt.py" -h
fi

ZIP_PATH=""
if [ -f "$1" ]; then
  ZIP_PATH="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
  shift
fi

case "${1:-}" in
  -h|--help|-l|--dry-run|--list|-e|--export-csv|-d|--export-dir)
    if [ -n "$ZIP_PATH" ]; then
      exec python3 "$SCRIPT_DIR/spot2yt.py" "$ZIP_PATH" "$@"
    else
      exec python3 "$SCRIPT_DIR/spot2yt.py" "$@"
    fi
    ;;
esac

BASE_TMP="${TMPDIR:-/tmp}"
[ -w "$BASE_TMP" ] || BASE_TMP="$HOME/.cache"
TMP_VENV="$BASE_TMP/spot2yt_env_$$"

cleanup() {
  rm -rf "$TMP_VENV"
}
trap cleanup EXIT INT TERM

echo "Creando entorno temporal limpio en $TMP_VENV..."
python3 -m venv "$TMP_VENV" || exit 1
"$TMP_VENV/bin/pip" install -q -r "$SCRIPT_DIR/requirements.txt" || exit 1

mkdir -p "$TMP_VENV/work"
cd "$TMP_VENV/work" || exit 1

AUTH_ARG=""
if [ -s "$SCRIPT_DIR/browser.json" ]; then
  cp "$SCRIPT_DIR/browser.json" "$TMP_VENV/work/browser.json"
  AUTH_ARG="--auth browser.json"
else
  "$TMP_VENV/bin/ytmusicapi" browser
  if [ -s "$TMP_VENV/work/browser.json" ]; then
    cp "$TMP_VENV/work/browser.json" "$SCRIPT_DIR/browser.json"
    AUTH_ARG="--auth browser.json"
  fi
fi

[ -n "$AUTH_ARG" ] || { echo "Error: No se genero el archivo de autenticacion."; exit 1; }

[ -f "$SCRIPT_DIR/cache_busquedas.json" ] && cp "$SCRIPT_DIR/cache_busquedas.json" "$TMP_VENV/work/cache_busquedas.json"
[ -f "$SCRIPT_DIR/playlists_creadas.json" ] && cp "$SCRIPT_DIR/playlists_creadas.json" "$TMP_VENV/work/playlists_creadas.json"

if [ -n "$ZIP_PATH" ]; then
  "$TMP_VENV/bin/python3" "$SCRIPT_DIR/spot2yt.py" "$ZIP_PATH" $AUTH_ARG "$@"
else
  "$TMP_VENV/bin/python3" "$SCRIPT_DIR/spot2yt.py" $AUTH_ARG "$@"
fi

[ -f "$TMP_VENV/work/cache_busquedas.json" ] && cp "$TMP_VENV/work/cache_busquedas.json" "$SCRIPT_DIR/cache_busquedas.json"
[ -f "$TMP_VENV/work/playlists_creadas.json" ] && cp "$TMP_VENV/work/playlists_creadas.json" "$SCRIPT_DIR/playlists_creadas.json"
[ -f "$TMP_VENV/work/no_encontradas.txt" ] && cp "$TMP_VENV/work/no_encontradas.txt" "$SCRIPT_DIR/no_encontradas.txt"
[ -f "$TMP_VENV/work/spot2yt.log" ] && cp "$TMP_VENV/work/spot2yt.log" "$SCRIPT_DIR/spot2yt.log"

echo "Limpieza completada: entorno temporal eliminado."
