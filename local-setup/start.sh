#!/bin/sh
# Start Bitwarden lite (SQLite) and Mailpit in a colima profile of their own. Ports are bound to 127.0.0.1 only.
#   ./start.sh                 options, as environment variables: BWX_PROFILE, LITE_TAG
set -e
cd "$(dirname "$0")"
PROFILE="${BWX_PROFILE:-bwx-check}"
LITE_TAG="${LITE_TAG:-2026.11.3}"
[ -f settings.env ] || sed "s/__UUIDGEN__/$(uuidgen | tr 'A-Z' 'a-z')/" settings.env.example > settings.env
# colima start switches the global Docker context. Remember the one in use now, so stop.sh can put it back.
[ -f .docker-context ] || docker context show > .docker-context
colima status "$PROFILE" >/dev/null 2>&1 || colima start "$PROFILE" --vm-type vz --cpu 4 --memory 6 --disk 20
export DOCKER_CONTEXT="colima-$PROFILE"
docker network inspect bwx-net >/dev/null 2>&1 || docker network create bwx-net >/dev/null
docker start bwx-mailpit >/dev/null 2>&1 || docker run -d --name bwx-mailpit --network bwx-net \
  -p 127.0.0.1:8025:8025 axllent/mailpit:v1.27 >/dev/null
if docker start bwx-lite >/dev/null 2>&1; then
  echo "Reusing the existing bwx-lite container (LITE_TAG is only read when the container is created)."
else
  docker run -d --name bwx-lite --network bwx-net \
    --env-file settings.env -p 127.0.0.1:8088:8080 \
    -v bwx-data:/etc/bitwarden -v bwx-logs:/var/log/bitwarden \
    "ghcr.io/bitwarden/lite:$LITE_TAG" >/dev/null
fi
printf 'waiting for the API'
tries=0
until curl -fs http://127.0.0.1:8088/api/alive >/dev/null; do
  tries=$((tries + 1))
  if [ "$tries" -gt 150 ]; then echo; echo "No answer on http://127.0.0.1:8088 after 5 minutes. Try: docker logs bwx-lite"; exit 1; fi
  printf .; sleep 2
done
echo ' up'
echo "Lite: http://localhost:8088   Mail: http://localhost:8025"
