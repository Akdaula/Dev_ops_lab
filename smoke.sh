#!/usr/bin/env bash
set -euo pipefail
base=${BASE_URL:-http://localhost:8080}
json='Content-Type: application/json'

check() { # check <expected-code> <curl args...>
  local expected=$1; shift
  local code
  code=$(curl -sS -o /tmp/lab-body.json -w '%{http_code}' "$@")
  if [ "$code" != "$expected" ]; then
    echo "FAIL: expected $expected, got $code for: $*" >&2
    cat /tmp/lab-body.json >&2
    exit 1
  fi
}

# Health
curl -fsS "$base/health" | grep -q '"ok"'

# Create (valid / invalid)
marker="ci-task-$(date +%s)-$RANDOM"
check 201 -H "$json" -d "{\"title\":\"$marker\"}" "$base/tasks"
grep -q '"status":"pending"' /tmp/lab-body.json
id=$(sed -E 's/.*"id":([0-9]+).*/\1/' /tmp/lab-body.json)
check 400 -H "$json" -d '{"title":""}' "$base/tasks"

# Retrieval
curl -fsS "$base/tasks" | grep -q "$marker"

# Update status
check 200 -X PATCH -H "$json" -d '{"status":"done"}' "$base/tasks/$id"
grep -q '"status":"done"' /tmp/lab-body.json
check 400 -X PATCH -H "$json" -d '{"status":"archived"}' "$base/tasks/$id"
check 400 -X PATCH -H "$json" -d 'not-json' "$base/tasks/$id"
check 404 -X PATCH -H "$json" -d '{"status":"done"}' "$base/tasks/999999999"

# Filtering
check 200 "$base/tasks?status=done"
grep -q "$marker" /tmp/lab-body.json
check 200 "$base/tasks?status=pending"
if grep -q "$marker" /tmp/lab-body.json; then
  echo "FAIL: done task returned by status=pending filter" >&2; exit 1
fi
check 400 "$base/tasks?status=unknown"

# Metrics
check 200 "$base/metrics"
grep -q '"done"' /tmp/lab-body.json
grep -q '"pending"' /tmp/lab-body.json

echo 'All smoke tests passed'
