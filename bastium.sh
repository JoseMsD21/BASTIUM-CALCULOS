#!/usr/bin/env sh
# Bastium · suite de gestión en Linux o macOS. "./bastium.sh demo" abre datos ficticios.
cd "$(dirname "$0")" || exit 1
MODO=""
[ "$1" = "demo" ] && MODO="--demo"
PY=$(command -v python3 || command -v python)
if [ -z "$PY" ]; then
  echo "Bastium necesita Python 3.13 o superior: https://www.python.org/downloads/"
  exit 1
fi
exec "$PY" scripts/arranque_bastium.py --app gestor $MODO
