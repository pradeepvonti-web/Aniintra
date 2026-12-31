#!/usr/bin/env bash
set -eu
root="$PWD"
tmp=$(mktemp -d)
api=""
web=""
cleanup() {
  if [ -n "$api" ]; then kill "$api" 2>/dev/null || true; fi
  if [ -n "$web" ]; then kill "$web" 2>/dev/null || true; fi
  rm -rf "$tmp"
}
trap cleanup EXIT
export APP_ENV=test DATABASE_URL="sqlite:///$tmp/test.db" PYTHONPATH="$root"
cd "$tmp"
"$root/.venv/bin/python" -m services.api.tools seed
cp .local/accounts.json .
"$root/.venv/bin/uvicorn" services.api.main:app --host 127.0.0.1 --port 8000 >api.log 2>&1 &
api=$!
(cd "$root/apps/web" && exec node node_modules/next/dist/bin/next start -H 127.0.0.1 -p 3100) >web.log 2>&1 &
web=$!
for _ in {1..30};do
  kill -0 "$api" && kill -0 "$web" || { cat api.log web.log; exit 1; }
  if curl -fs http://127.0.0.1:8000/health/ready >/dev/null && curl -fs http://127.0.0.1:3100 >/dev/null; then break; fi
  sleep 1
done
"${BROWSER_PYTHON:-$root/.venv/bin/python}" "$root/scripts/browser.py"
