#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

cd "$PROJECT_DIR"

if [ ! -f ".env" ]; then
  echo "[ERROR] .env 파일이 없습니다. README의 .env 설정 단계를 먼저 진행하세요."
  exit 1
fi

echo "[INFO] Building image..."
docker compose build fortune-bot

echo "[INFO] Running fortune bot once..."
docker compose run --rm fortune-bot
