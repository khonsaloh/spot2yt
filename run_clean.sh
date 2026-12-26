#!/bin/sh
if [ -z "$1" ]; then
  echo "Uso: ./run_clean.sh <ruta_al_archivo_spotify.zip> [--dry-run | --only NOMBRE]"
  exit 1
fi

ZIP_PATH=$(readlink -f "$1")
shift
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

if [ "$1" = "--dry-run" ] || [ "$1" = "--export-csv" ] || [ "$1" = "--export-dir" ]; then
  python3 "$SCRIPT_DIR/spot2yt.py" "$ZIP_PATH" $AUTH_ARG "$@"
  exit $?
fi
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
if [ -f "$SCRIPT_DIR/oauth.json" ]; then
  cp "$SCRIPT_DIR/oauth.json" "$TMP_VENV/work/oauth.json"
  AUTH_ARG="--auth oauth.json"
elif [ -f "$SCRIPT_DIR/browser.json" ]; then
  cp "$SCRIPT_DIR/browser.json" "$TMP_VENV/work/browser.json"
  AUTH_ARG="--auth browser.json"
elif [ "$1" != "--dry-run" ]; then
  printf "Metodo de autenticacion: [1] OAuth (Client ID)  [2] Browser (cabeceras) [1/2]: "
  read -r choice
  if [ "$choice" = "2" ]; then
    "$TMP_VENV/bin/ytmusicapi" browser || exit 1
    if [ -f "$TMP_VENV/work/browser.json" ]; then
      cp "$TMP_VENV/work/browser.json" "$SCRIPT_DIR/browser.json"
      AUTH_ARG="--auth browser.json"
    fi
  else
    "$TMP_VENV/bin/ytmusicapi" oauth || exit 1
    if [ -f "$TMP_VENV/work/oauth.json" ]; then
      cp "$TMP_VENV/work/oauth.json" "$SCRIPT_DIR/oauth.json"
      AUTH_ARG="--auth oauth.json"
    fi
  fi
fi

"$TMP_VENV/bin/python3" "$SCRIPT_DIR/spot2yt.py" "$ZIP_PATH" "$@"

[ -f "$TMP_VENV/work/no_encontradas.txt" ] && cp "$TMP_VENV/work/no_encontradas.txt" "$SCRIPT_DIR/no_encontradas.txt"
[ -f "$TMP_VENV/work/spot2yt.log" ] && cp "$TMP_VENV/work/spot2yt.log" "$SCRIPT_DIR/spot2yt.log"
echo "Limipieza completada: entorno temporal eliminado."
