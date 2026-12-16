#!/bin/sh
set -eu
if [ "$#" -ne 1 ]; then
  echo "Usage: sh run-video-local.sh IMAGE" >&2
  exit 2
fi
image="$1"
socket_dir="$HOME/.ariadne-comfy-local"
state_dir="${ARIADNE_LOCAL_STATE_DIR:-$HOME/.local/share/ariadne-comfy-local-video}"
runtime_dir="${ARIADNE_VIDEO_RUNTIME_DIR:-$HOME/.local/share/ariadne-comfy-video-runtime}"
digest=9c1da7aad0fa6c13b4a5c1e7985be0d13f8526a96284573acaf3d55ead6d3fe8
for directory in "$socket_dir" "$state_dir" "$runtime_dir"; do
  if [ ! -e "$directory" ]; then
    install -d -m 700 "$directory"
  fi
done
if [ ! -f "$runtime_dir/$digest/.complete" ]; then
  echo "Downloading the pinned PyAV video runtime from PyPI (first start only)..."
  docker run --rm --pull never --read-only --cap-drop ALL --security-opt no-new-privileges \
    --user "$(id -u):$(id -g)" --mount "type=bind,src=$runtime_dir,dst=/runtime" \
    --entrypoint python "$image" -m prototype.prepare_video /runtime
fi
exec docker run --rm --pull never --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --memory 4g --cpus 2 --pids-limit 256 \
  --user "$(id -u):$(id -g)" --init --stop-timeout 30 \
  --tmpfs /tmp:rw,nosuid,nodev,size=768m \
  --mount "type=bind,src=$socket_dir,dst=/run/ariadne-home/.ariadne-comfy-local" \
  --mount "type=bind,src=$state_dir,dst=/state" \
  --mount "type=bind,src=$runtime_dir/$digest,dst=/video-runtime,readonly" "$image"
