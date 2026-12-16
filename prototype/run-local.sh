#!/bin/sh
set -eu
if [ "$#" -ne 1 ]; then
  echo "Usage: sh prototype/run-local.sh IMAGE" >&2
  exit 2
fi
socket_dir="$HOME/.ariadne-comfy-local"
state_dir="${ARIADNE_LOCAL_STATE_DIR:-$HOME/.local/share/ariadne-comfy-local}"
if [ ! -e "$socket_dir" ]; then
  install -d -m 700 "$socket_dir"
fi
if [ ! -e "$state_dir" ]; then
  install -d -m 700 "$state_dir"
fi
exec docker run --rm --pull never --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --memory 4g --cpus 2 --pids-limit 256 \
  --user "$(id -u):$(id -g)" --init --stop-timeout 30 \
  --tmpfs /tmp:rw,nosuid,nodev,size=512m \
  --mount "type=bind,src=$socket_dir,dst=/run/ariadne-home/.ariadne-comfy-local" \
  --mount "type=bind,src=$state_dir,dst=/state" "$1"
