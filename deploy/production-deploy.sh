#!/usr/bin/env bash
set -Eeuo pipefail

readonly STACK_DIR="/opt/stacks/s3geo"
readonly DOCKGE_CONTAINER="dockge_dockge_1"
readonly DEPLOY_LOCK="/run/lock/s3geo-production-deploy.lock"

log() {
  printf '[s3geo-deploy] %s\n' "$*"
}

compose_config() {
  docker exec "$DOCKGE_CONTAINER" sh -lc \
    'cd /opt/stacks/s3geo && docker compose config --quiet'
}

compose_up() {
  docker exec "$DOCKGE_CONTAINER" sh -lc \
    'cd /opt/stacks/s3geo && docker compose up -d --build --remove-orphans'
}

requested_command="${SSH_ORIGINAL_COMMAND:-}"
if [[ ! "$requested_command" =~ ^deploy[[:space:]]+([0-9a-f]{40})$ ]]; then
  log "Rejected command. Expected: deploy <40-character commit SHA>."
  exit 64
fi
readonly REQUESTED_SHA="${BASH_REMATCH[1]}"

exec 9>"$DEPLOY_LOCK"
if ! flock -n 9; then
  log "Another production deployment is already running."
  exit 75
fi

cd "$STACK_DIR"
test -f .env
git fetch --prune origin main

if ! git merge-base --is-ancestor "$REQUESTED_SHA" origin/main; then
  log "Requested commit is not present on origin/main: $REQUESTED_SHA"
  exit 65
fi

readonly PREVIOUS_SHA="$(git rev-parse HEAD)"
deployment_started=false

rollback() {
  exit_code=$?
  trap - ERR
  if [[ "$deployment_started" == true ]]; then
    log "Deployment failed; rolling back to $PREVIOUS_SHA"
    git reset --hard "$PREVIOUS_SHA"
    compose_config
    compose_up
  fi
  exit "$exit_code"
}
trap rollback ERR

log "Deploying $REQUESTED_SHA (previous: $PREVIOUS_SHA)"
git reset --hard "$REQUESTED_SHA"
deployment_started=true
compose_config
compose_up

for attempt in {1..30}; do
  if curl -fsS http://127.0.0.1:8000/api/v1/health >/dev/null \
    && curl -fsS http://127.0.0.1:8080/ >/dev/null; then
    log "Deployment healthy at $REQUESTED_SHA"
    trap - ERR
    exit 0
  fi
  log "Health check attempt $attempt/30 failed; retrying in 5 seconds."
  sleep 5
done

log "Health checks did not pass before the timeout."
false
