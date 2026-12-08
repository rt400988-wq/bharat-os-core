#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="$ROOT_DIR/docker-compose.vm.yml"
MIN_FREE_MB="${MIN_FREE_MB:-1024}"

cd "$ROOT_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: docker is required" >&2
  exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
  echo "ERROR: Docker Compose v2 is required" >&2
  exit 1
fi
if [[ ! -f .env ]]; then
  echo "ERROR: create .env with DOMAIN=<VM_PUBLIC_IP>.sslip.io before deploying" >&2
  exit 1
fi
# Compose validates DOMAIN through ${DOMAIN:?}; this gives a clearer preflight error.
set -a
# shellcheck disable=SC1091
source .env
set +a
if [[ -z "${DOMAIN:-}" ]]; then
  echo "ERROR: DOMAIN is missing from .env" >&2
  exit 1
fi

free_mb="$(df -Pm "$ROOT_DIR" | awk 'NR==2 {print $4}')"
if [[ -z "$free_mb" || "$free_mb" -lt "$MIN_FREE_MB" ]]; then
  echo "ERROR: only ${free_mb:-unknown} MB is free; need at least ${MIN_FREE_MB} MB" >&2
  exit 1
fi
echo "Disk preflight: ${free_mb} MB free (minimum ${MIN_FREE_MB} MB)."

git fetch origin main
git checkout main
git pull --ff-only origin main

mkdir -p data/kcc benchmarks/results
docker compose -f "$COMPOSE_FILE" up -d --build

for attempt in $(seq 1 30); do
  if docker compose -f "$COMPOSE_FILE" exec -T app python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:3000/api/health", timeout=3)' >/dev/null 2>&1; then
    break
  fi
  if [[ "$attempt" == 30 ]]; then
    echo "ERROR: app health check did not become ready" >&2
    docker compose -f "$COMPOSE_FILE" logs --tail=80 app
    exit 1
  fi
  sleep 2
done

echo "Running live KCC benchmark inside the app container..."
docker compose -f "$COMPOSE_FILE" exec -T app python benchmarks/evaluate.py >/tmp/bharat-os-benchmark.json

docker image prune -f

final_free_mb="$(df -Pm "$ROOT_DIR" | awk 'NR==2 {print $4}')"
echo "Deployment complete. DOMAIN=${DOMAIN}"
echo "Benchmark report: $ROOT_DIR/benchmarks/results/report.json"
echo "Disk after cleanup: ${final_free_mb} MB free."
