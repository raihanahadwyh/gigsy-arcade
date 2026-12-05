#!/usr/bin/env bash
# Search the whole git history for things that look like keys. Run before every push.
set -uo pipefail
cd "$(dirname "$0")/.."
if git log --all -p | grep -nE '(sk-[A-Za-z0-9_-]{20,}|sk-proj-[A-Za-z0-9_-]{10,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----)' ; then
  echo "Possible secret found in history. Revoke the key, then clean the history." >&2
  exit 1
fi
if git ls-files --error-unmatch .env >/dev/null 2>&1; then echo ".env is tracked by git!" >&2; exit 1; fi
echo "No keys found in git history."
