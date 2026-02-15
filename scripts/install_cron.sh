#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
RUN_SCRIPT="$PROJECT_DIR/scripts/run_once.sh"
LOG_FILE="$PROJECT_DIR/logs/cron.log"

mkdir -p "$PROJECT_DIR/logs"

CRON_TZ_LINE="CRON_TZ=Asia/Seoul"
CRON_JOB_LINE="0 9 * * * /bin/bash '$RUN_SCRIPT' >> '$LOG_FILE' 2>&1"

TMP_FILE="$(mktemp)"
crontab -l 2>/dev/null > "$TMP_FILE" || true

if ! grep -Fq "$CRON_TZ_LINE" "$TMP_FILE"; then
  echo "$CRON_TZ_LINE" >> "$TMP_FILE"
fi

if grep -Fq "$CRON_JOB_LINE" "$TMP_FILE"; then
  echo "[INFO] Cron job already exists."
else
  echo "$CRON_JOB_LINE" >> "$TMP_FILE"
  crontab "$TMP_FILE"
  echo "[INFO] Installed cron job: $CRON_JOB_LINE"
fi

rm -f "$TMP_FILE"

echo "[INFO] Current crontab:"
crontab -l
