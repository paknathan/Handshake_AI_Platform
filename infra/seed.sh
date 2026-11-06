#!/usr/bin/env bash
# Fill the cluster's (empty) MongoDB with the seed data (SEED=5), from your laptop.
#
#   infra/seed.sh                 # the base data set: 200 students, 50 companies, 300 jobs, 1,500 applications, 100 events
#   infra/seed.sh --scale load    # the big data set for the JMeter tests
#
# How: a temporary kubectl port-forward to the database, and the same seed tool you use locally. The password is read from the
# cluster's Secret into this script's memory and handed to the tool; it is never printed or written to a file. Replaces any data
# already there (it asks first).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need kubectl "Install it with: brew install kubectl"
ROOT="$(repo_root)"
PY="$ROOT/backend/venv/bin/python"; [ -x "$PY" ] || PY="python3"
PORT=27018

read -r -p "This REPLACES the data in the cluster's MongoDB with fresh seed data. Continue? [y/N] " go
[ "$go" = "y" ] || fail "Cancelled, nothing changed."

PASSWORD="$(kubectl get secret p05-secrets -n "$NAMESPACE" -o jsonpath='{.data.MONGO_PASSWORD}' | base64 -d)"
[ -n "$PASSWORD" ] || fail "Could not read the p05-secrets Secret. Has the system been deployed (infra/deploy.sh)?"

kubectl port-forward -n "$NAMESPACE" svc/p05-mongo "$PORT:27017" > /dev/null &
FORWARD=$!
trap 'kill $FORWARD 2> /dev/null || true' EXIT
for _ in $(seq 1 30); do (echo > "/dev/tcp/127.0.0.1/$PORT") 2> /dev/null && break; sleep 1; done

say "Seeding (SEED=5) through the port-forward"
cd "$ROOT/backend"
MONGO_HOST=127.0.0.1 MONGO_PORT="$PORT" MONGO_USER=handshake MONGO_PASSWORD="$PASSWORD" "$PY" -m tools.seed_generator --reset "$@"
echo "Done. Every seeded account has the password Password123! (this is test data)."
