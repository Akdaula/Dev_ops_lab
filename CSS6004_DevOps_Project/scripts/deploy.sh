#!/usr/bin/env bash
set -euo pipefail
case "${1:-}" in
  deploy/stable.env|deploy/candidate.env|deploy/incident.env) envfile="$1" ;;
  *) echo "Usage: bash scripts/deploy.sh deploy/{stable,candidate,incident}.env" >&2; exit 2 ;;
esac
docker compose --env-file "$envfile" config --quiet
docker compose --env-file "$envfile" up -d --wait --wait-timeout 45
