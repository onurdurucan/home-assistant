#!/bin/bash
# Started by the Windows scheduled task. Retries, because Google Drive or Wi-Fi may not be ready yet.
cd "$(dirname "$0")/.." || exit 1
for wait in 0 60 600 1800; do
    sleep "$wait"
    "$HOME/.local/bin/uv" run -q scripts/copy_backups.py && exit 0
done >> docs/local/copy-backups.log 2>&1
exit 1
