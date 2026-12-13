#!/bin/sh
# Remove the two containers and the colima profile, then put back the Docker context start.sh found.
#   ./stop.sh                  KEEP_VM=1 stops the profile and keeps it, with its data, for next time
# See docs/local-setup.md for a data disk that "colima delete" left behind on one run.
cd "$(dirname "$0")"
PROFILE="${BWX_PROFILE:-bwx-check}"
export DOCKER_CONTEXT="colima-$PROFILE"
docker rm -f bwx-lite bwx-mailpit 2>/dev/null
colima stop "$PROFILE"
[ "${KEEP_VM:-0}" = 1 ] || colima delete "$PROFILE" --force
unset DOCKER_CONTEXT
if [ -f .docker-context ]; then
  docker context use "$(cat .docker-context)" >/dev/null && rm .docker-context
fi
echo "Docker context: $(docker context show)"
