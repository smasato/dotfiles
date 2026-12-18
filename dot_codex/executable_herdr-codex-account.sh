#!/bin/sh
# Keep the hook command stable for existing hooks.json entries.
# Async execution belongs to Codex, not to a detached child of this script.
exec python3 "$(dirname "$0")/herdr-codex-account.py" "$@"
