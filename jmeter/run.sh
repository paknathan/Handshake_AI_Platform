#!/usr/bin/env bash
# Lab 2, Part 5: run the JMeter plans in non-GUI mode at every concurrency level, then summarize and plot.
#
#   jmeter/run.sh crud                 login, job_search, apply, event at 100 200 300 400 500 users
#   jmeter/run.sh assistant            assistant chat at 5 10 20 50 users (needs Ollama)
#   jmeter/run.sh apply                one plan at its levels
#   LEVELS="2" jmeter/run.sh crud      a quick smoke run first: 2 users per plan
#
# Settings (environment): LEVELS, LOOPS (requests per user; default 5, assistant 2), RAMPUP (seconds, default 10),
# HOST/PORT/PROTOCOL (the gateway; default localhost:9050 http), COOLDOWN (seconds between levels), JMETER (binary).
#
# Per level it writes to jmeter/results/:
#   <plan>_<users>.jtl          every sample (the raw results)
#   <plan>_<users>_stats.csv    `docker stats` every few seconds while the level runs (CPU per container)
#   <plan>_<users>_lag.txt      apply/event: Kafka consumer-group lag while it runs and until the workers catch up
#   html/<plan>_<users>/        JMeter's HTML dashboard (not committed; open index.html for screenshots)
#   logs/<plan>_<users>.log     the JMeter log
#   levels.csv                  plan, users, loops, start and end time of every level (used by analyze.py)
# and finally runs analyze.py: summary.md, summary.csv and the graphs.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
JM_DIR="$ROOT/jmeter"
RESULTS="$JM_DIR/results"
DATA="$JM_DIR/data"
JMETER="${JMETER:-jmeter}"
PY="${PYTHON:-$([ -x "$ROOT/backend/venv/bin/python" ] && echo "$ROOT/backend/venv/bin/python" || echo python3)}"
HOST="${HOST:-localhost}"; PORT="${PORT:-9050}"; PROTOCOL="${PROTOCOL:-http}"; RAMPUP="${RAMPUP:-10}"
# CPU and Kafka lag are sampled from the LOCAL Docker stack, so they only mean something when the target is local.
case "$HOST" in localhost|127.0.0.1|host.docker.internal) REMOTE="" ;; *) REMOTE="--remote" ;; esac
[ -n "$REMOTE" ] && echo "Remote target $HOST: CPU and Kafka-lag sampling is off (it would watch this laptop, not $HOST)."

command -v "$JMETER" >/dev/null || { echo "JMeter not found: brew install jmeter (or set JMETER=/path/to/bin/jmeter)"; exit 1; }
mkdir -p "$RESULTS/html" "$RESULTS/logs"
[ -f "$RESULTS/levels.csv" ] || echo "plan,users,loops,start,end,drained" > "$RESULTS/levels.csv"

sample_stats() {  # CPU and memory of every p05 container, every few seconds
  local out="$1"
  echo "time,container,cpu,mem" > "$out"
  while true; do
    docker stats --no-stream --format '{{.Name}},{{.CPUPerc}},{{.MemUsage}}' 2>/dev/null \
      | grep -E '^p05' | sed "s/^/$(date +%s),/" >> "$out" || true
    sleep 2
  done
}

lag_snapshot() {  # one snapshot of every consumer group's lag
  echo "# $(date +%s)"
  docker exec p05-kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
    --describe --all-groups 2>/dev/null | grep -E '^(GROUP|[a-z])' || true
}

total_lag() {  # sum of the LAG column over the application and event workers' groups
  lag_snapshot | awk '$1=="application"||$1=="event"||$1=="notification" {if ($6 ~ /^[0-9]+$/) s+=$6} END {print s+0}'
}

run_level() {
  local plan="$1" users="$2" loops="$3" timeout="$4"
  local name="${plan}_${users}"
  echo
  echo "=== $plan: $users users x $loops requests (ramp-up ${RAMPUP}s) ==="
  "$PY" "$JM_DIR/make_data.py" "$plan" --users "$users" --loops "$loops"

  local stats_pid="" lag_pid=""
  [ -z "$REMOTE" ] && { sample_stats "$RESULTS/${name}_stats.csv" & stats_pid=$!; }
  if [ -z "$REMOTE" ] && { [ "$plan" = apply ] || [ "$plan" = event ]; }; then
    : > "$RESULTS/${name}_lag.txt"
    ( while true; do lag_snapshot >> "$RESULTS/${name}_lag.txt"; sleep 3; done ) & lag_pid=$!
  fi

  rm -rf "$RESULTS/html/$name"
  rm -f "$RESULTS/$name.jtl"   # JMeter refuses to build the HTML report into a results file that is not empty
  local start end drained=""
  start=$(date +%s)
  "$JMETER" -n -t "$JM_DIR/plans/$plan.jmx" -l "$RESULTS/$name.jtl" -j "$RESULTS/logs/$name.log" \
    -e -o "$RESULTS/html/$name" \
    -Jusers="$users" -Jloops="$loops" -Jrampup="$RAMPUP" -Jdata_dir="$DATA" \
    -Jhost="$HOST" -Jport="$PORT" -Jprotocol="$PROTOCOL" -Jtimeout_ms="$timeout" \
    -Jjmeter.save.saveservice.output_format=csv -Jjmeter.save.saveservice.print_field_names=true \
    | grep -E '^summary =|Err:|Tidying|end of run|[Ee]rror' || true
  end=$(date +%s)
  [ -s "$RESULTS/$name.jtl" ] || { echo "JMeter wrote no results: see $RESULTS/logs/$name.log"; exit 1; }

  if [ -n "$lag_pid" ]; then  # keep watching until the workers have caught up (at most 3 minutes)
    for _ in $(seq 1 60); do
      if [ "$(total_lag)" = 0 ]; then drained=$(( $(date +%s) - end )); break; fi
      sleep 3
    done
    kill "$lag_pid" 2>/dev/null || true
    lag_snapshot >> "$RESULTS/${name}_lag.txt"
    echo "workers caught up ${drained:-?} s after the last request"
  fi
  [ -n "$stats_pid" ] && kill "$stats_pid" 2>/dev/null || true
  wait 2>/dev/null || true
  echo "$plan,$users,$loops,$start,$end,$drained" >> "$RESULTS/levels.csv"
  sleep "${COOLDOWN:-5}"
}

run_plan() {
  local plan="$1"
  if [ "$plan" = assistant ]; then
    for u in ${LEVELS:-5 10 20 50}; do COOLDOWN="${COOLDOWN:-30}" run_level assistant "$u" "${LOOPS:-2}" 200000; done
  else
    for u in ${LEVELS:-100 200 300 400 500}; do run_level "$plan" "$u" "${LOOPS:-5}" 60000; done
  fi
}

case "${1:-}" in
  crud) for p in login job_search apply event; do run_plan "$p"; done ;;
  assistant|login|job_search|apply|event) run_plan "$1" ;;
  all) for p in login job_search apply event assistant; do run_plan "$p"; done ;;
  *) echo "usage: jmeter/run.sh crud|assistant|all|login|job_search|apply|event"; exit 2 ;;
esac

"$PY" "$JM_DIR/analyze.py" $REMOTE
