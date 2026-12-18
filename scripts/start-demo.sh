#!/bin/sh
set -eu
umask 077
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
test -d "$ROOT"
PROJECT=${1:-procureai-demo}
DEMO_PORT=${2:-5180}
case "$PROJECT" in ''|[!a-z0-9]*|*[!a-z0-9_-]*) echo 'Nombre de proyecto inválido' >&2; exit 1;; esac
case "$DEMO_PORT" in ''|*[!0-9]*) echo 'Puerto inválido' >&2; exit 1;; esac
test "$DEMO_PORT" -ge 1024 && test "$DEMO_PORT" -le 65535
export DEMO_PORT
LOCAL="$ROOT/.demo/$PROJECT"
mkdir -p "$LOCAL"
chmod 700 "$ROOT/.demo" "$LOCAL"
if [ "$PROJECT" = procureai-demo ] && [ ! -f "$LOCAL/demo.env" ] && [ -f "$ROOT/.demo/demo.env" ]; then
  cp "$ROOT/.demo/demo.env" "$LOCAL/demo.env"
fi
if [ ! -f "$LOCAL/demo.env" ]; then
  PASSWORD=$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')
  printf 'DEMO_DB_PASSWORD=%s\n' "$PASSWORD" > "$LOCAL/demo.env"
fi
compose() {
  docker compose --project-directory "$ROOT" --env-file "$LOCAL/demo.env" -p "$PROJECT" -f "$ROOT/compose.demo.yaml" "$@"
}
compose config --quiet
compose up -d --build --wait --wait-timeout 240
compose cp seed:/data/demo/credentials.json "$LOCAL/credentials.json"
chmod 600 "$LOCAL/credentials.json" "$LOCAL/demo.env"
compose exec -T api python -c "import urllib.request; urllib.request.urlopen('http://frontend/', timeout=10)"
printf 'Demo: http://127.0.0.1:%s/\nCredenciales locales: %s/credentials.json\nGuía: docs/EVALUATOR.md\n' "$DEMO_PORT" "$LOCAL"
