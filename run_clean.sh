#!/bin/sh

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

show_help() {
  if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
    C_RST="\033[0m"
    C_BLD="\033[1m"
    C_CYN="\033[1;36m"
    C_YLW="\033[1;33m"
    C_GRN="\033[1;32m"
    C_DIM="\033[0;37m"
  else
    C_RST="" C_BLD="" C_CYN="" C_YLW="" C_GRN="" C_DIM=""
  fi

  printf "${C_BLD}Uso:${C_RST} ${C_GRN}./run_clean.sh${C_RST} ${C_YLW}<modo> <archivo>${C_RST} [opciones]\n\n"
  printf "${C_CYN}Modos disponibles:${C_RST}\n"
  printf "  ${C_YLW}%-10s${C_RST} ${C_DIM}%-14s${C_RST} %s\n" "spot2yt" "<spotify.zip>" "Spotify ZIP/CSV -> YouTube Music (venv efimero en /tmp)"
  printf "  ${C_YLW}%-10s${C_RST} ${C_DIM}%-14s${C_RST} %s\n" "yt2spot" "<takeout.zip>" "Google Takeout ZIP -> Spotify (directo, sin dependencias)"
  printf "  ${C_YLW}%-10s${C_RST} ${C_DIM}%-14s${C_RST} %s\n\n" "deezer" "<zip_o_csv>" "Spotify/Takeout ZIP o CSV -> Deezer (directo, sin dependencias)"

  printf "${C_CYN}Opciones comunes:${C_RST}\n"
  printf "  ${C_YLW}%-18s${C_RST} %s\n" "-l, --dry-run" "Simular y listar playlists sin modificar ningun servicio"
  printf "  ${C_YLW}%-18s${C_RST} %s\n" "-s, --select" "Menu numerado interactivo para elegir playlists"
  printf "  ${C_YLW}%-18s${C_RST} %s\n" "-o, --only TXT" "Filtrar playlists por nombre"
  printf "  ${C_YLW}%-18s${C_RST} %s\n\n" "-h, --help" "Mostrar esta ayuda (o la ayuda detallada de cada modo)"

  printf "${C_CYN}Ejemplos:${C_RST}\n"
  printf "  ${C_GRN}./run_clean.sh spot2yt mi_spotify.zip -s${C_RST}\n"
  printf "  ${C_GRN}./run_clean.sh yt2spot takeout.zip -s${C_RST}\n"
  printf "  ${C_GRN}./run_clean.sh deezer mi_spotify.zip -l${C_RST}\n"
}

case "${1:-}" in
  ""|-h|--help)
    show_help
    exit 0
    ;;
  yt2spot)
    shift
    exec python3 "$SCRIPT_DIR/src/yt2spot.py" "$@"
    ;;
  deezer|to_deezer)
    shift
    exec python3 "$SCRIPT_DIR/src/to_deezer.py" "$@"
    ;;
  spot2yt)
    shift
    ;;
esac

if [ -z "$1" ] || [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
  exec python3 "$SCRIPT_DIR/src/spot2yt.py" -h
fi

ZIP_PATH=""
if [ -f "$1" ]; then
  ZIP_PATH="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
  shift
fi

case "${1:-}" in
  -h|--help|-l|--dry-run|--list|-e|--export-csv|-d|--export-dir)
    if [ -n "$ZIP_PATH" ]; then
      exec python3 "$SCRIPT_DIR/src/spot2yt.py" "$ZIP_PATH" "$@"
    else
      exec python3 "$SCRIPT_DIR/src/spot2yt.py" "$@"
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
  "$TMP_VENV/bin/python3" "$SCRIPT_DIR/src/spot2yt.py" "$ZIP_PATH" $AUTH_ARG "$@"
else
  "$TMP_VENV/bin/python3" "$SCRIPT_DIR/src/spot2yt.py" $AUTH_ARG "$@"
fi

[ -f "$TMP_VENV/work/cache_busquedas.json" ] && cp "$TMP_VENV/work/cache_busquedas.json" "$SCRIPT_DIR/cache_busquedas.json"
[ -f "$TMP_VENV/work/playlists_creadas.json" ] && cp "$TMP_VENV/work/playlists_creadas.json" "$SCRIPT_DIR/playlists_creadas.json"
[ -f "$TMP_VENV/work/no_encontradas.txt" ] && cp "$TMP_VENV/work/no_encontradas.txt" "$SCRIPT_DIR/no_encontradas.txt"
[ -f "$TMP_VENV/work/spot2yt.log" ] && cp "$TMP_VENV/work/spot2yt.log" "$SCRIPT_DIR/spot2yt.log"

echo "Limpieza completada: entorno temporal eliminado."
