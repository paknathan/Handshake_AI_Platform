#!/usr/bin/env bash
# Lab rule: never commit virtual environments, node_modules, __pycache__, secrets or API keys.
# Fails if any tracked file matches a forbidden pattern.
set -euo pipefail

bad=$(git ls-files | grep -E '(^|/)(venv|\.venv|node_modules|__pycache__)/|\.pyc$|(^|/)\.env$|(^|/)\.env\.[^e]|\.pem$|\.key$|(^|/)id_rsa|credentials\.json$' | grep -v '\.env\.example$' || true)

if [ -n "$bad" ]; then
  echo "Forbidden files are tracked by git:" >&2
  echo "$bad" >&2
  exit 1
fi
echo "Repo hygiene OK: no venv, node_modules, caches, .env or key files are tracked."
