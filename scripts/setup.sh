#!/usr/bin/env bash
# One-command local setup for the Ariadne Mark ComfyUI nodes.
#
# Downloads the SDK 0.7.3b2 release archives, checks them against the SHA-256
# values pinned below, builds the local Docker image, creates a development
# kit outside ComfyUI and writes the adapter configuration.
#
# It never uses sudo, never pulls a prebuilt image, never replaces an existing
# kit and never touches ComfyUI's own Python environment unless --python is
# given. Re-running it is safe.
set -euo pipefail

SDK_VERSION='0.7.3b2'
RELEASE_URL="https://github.com/ariadne-mark/ariadne-mark/releases/download/v${SDK_VERSION}"
SOURCE_ARCHIVE="ariadne_mark-${SDK_VERSION}.tar.gz"
SOURCE_SHA256='7aa9c39ac86e9e82b73e44f487d686902b65c54be5fa0b2d20a4852e0431e18a'
# The sample archive keeps its historical filename in the 0.7.3b2 release.
SAMPLE_ARCHIVE='ariadne-mark-samples-0.7.3a4.tar.gz'
SAMPLE_SHA256='758cb97325a302a29eb0871ac30d4f2311771c53479ffa3fd7c15b557e45b3a0'
MIN_FREE_KIB=$((10 * 1024 * 1024))

NODE_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/ariadne-comfy"
DEFAULT_CONFIG_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/ariadne-comfy/config.json"
CONFIG_FILE=$DEFAULT_CONFIG_FILE
PUBLISHER='Example Studio'
COMFY_DIR=''
COMFY_PYTHON=''
CHECK_ONLY=0

usage() {
  cat <<'EOF'
Usage: scripts/setup.sh [options]

  --check             Check this machine and exit without changing anything.
  --publisher NAME    Publisher name written into your development kit
                      (default: "Example Studio").
  --comfy-dir DIR     Your ComfyUI directory. Detected automatically when this
                      node is cloned into ComfyUI/custom_nodes.
  --python PATH       The Python that launches ComfyUI. When given, the node's
                      requirements.txt is installed with it.
  --data-dir DIR      Where the SDK downloads and the private kit live
                      (default: ~/.local/share/ariadne-comfy).
  --config FILE       Where the adapter configuration is written
                      (default: ~/.config/ariadne-comfy/config.json).
  -h, --help          Show this help.
EOF
}

say() { printf '\n==> %s\n' "$*"; }
note() { printf '    %s\n' "$*"; }
die() { printf '\nSetup stopped: %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --check) CHECK_ONLY=1 ;;
    --publisher) [ $# -ge 2 ] || die '--publisher needs a value'; PUBLISHER=$2; shift ;;
    --comfy-dir) [ $# -ge 2 ] || die '--comfy-dir needs a value'; COMFY_DIR=$2; shift ;;
    --python) [ $# -ge 2 ] || die '--python needs a value'; COMFY_PYTHON=$2; shift ;;
    --data-dir) [ $# -ge 2 ] || die '--data-dir needs a value'; DATA_DIR=$2; shift ;;
    --config) [ $# -ge 2 ] || die '--config needs a value'; CONFIG_FILE=$2; shift ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; die "unknown option: $1" ;;
  esac
  shift
done

# ---------------------------------------------------------------- 1. checks
say 'Checking this machine'

[ "$(uname -s)" = 'Linux' ] || die "this setup supports Linux only; found $(uname -s). Windows and macOS are not supported yet."
[ "$(uname -m)" = 'x86_64' ] || die "this setup supports x86-64 only; found $(uname -m)."
[ -n "$PUBLISHER" ] || die '--publisher must not be empty'

for tool in docker curl tar sha256sum python3 df cmp find; do
  command -v "$tool" >/dev/null 2>&1 || die "'$tool' is not installed or not on PATH."
done
docker info >/dev/null 2>&1 || die "Docker is installed but this user cannot use it. Start Docker Engine and make sure '$(id -un)' may run 'docker info'."

if [ -n "$COMFY_PYTHON" ]; then
  "$COMFY_PYTHON" -c 'import sys' >/dev/null 2>&1 || die "--python is not a working Python: $COMFY_PYTHON"
  "$COMFY_PYTHON" -m pip --version >/dev/null 2>&1 || die "that Python has no pip. Install the node's requirements.txt with your own tool (for example 'uv pip install -r requirements.txt'), then run this script without --python."
fi

case "$DATA_DIR" in /*) ;; *) die '--data-dir must be an absolute path' ;; esac
case "$CONFIG_FILE" in /*) ;; *) die '--config must be an absolute path' ;; esac
case "$DATA_DIR" in *:*) die '--data-dir must not contain a colon (Docker volume syntax).' ;; esac

if [ -z "$COMFY_DIR" ]; then
  candidate=$(cd "$NODE_DIR/../.." && pwd -P)
  if [ -f "$candidate/main.py" ] && [ -d "$candidate/custom_nodes" ]; then
    COMFY_DIR=$candidate
  fi
else
  [ -d "$COMFY_DIR" ] || die "--comfy-dir does not exist: $COMFY_DIR"
  COMFY_DIR=$(cd "$COMFY_DIR" && pwd -P)
fi

# The kit holds signing keys. ComfyUI serves its input, output and temp
# folders over HTTP, so the kit and the configuration must live elsewhere.
if [ -n "$COMFY_DIR" ]; then
  case "$DATA_DIR/" in "$COMFY_DIR"/*) die 'keep --data-dir outside the ComfyUI directory: it holds signing keys.' ;; esac
  case "$CONFIG_FILE" in "$COMFY_DIR"/*) die 'keep --config outside the ComfyUI directory.' ;; esac
fi

probe=$DATA_DIR
while [ ! -d "$probe" ]; do probe=$(dirname "$probe"); done
free_kib=$(df -Pk "$probe" | awk 'NR==2 {print $4}')
if [ "$free_kib" -lt "$MIN_FREE_KIB" ]; then
  die "need at least 10 GiB free under $probe; found $((free_kib / 1024 / 1024)) GiB."
fi

note "Linux x86-64, Docker reachable, $((free_kib / 1024 / 1024)) GiB free."
note "Running as '$(id -un)'. ComfyUI must be started by this same user, or it cannot read the kit."
if [ -n "$COMFY_DIR" ]; then note "ComfyUI: $COMFY_DIR"; else note 'ComfyUI directory not detected (pass --comfy-dir to copy the sample input).'; fi

if [ "$CHECK_ONLY" -eq 1 ]; then
  say 'This machine can run the setup. Nothing was changed.'
  exit 0
fi

# ------------------------------------------------------------- 2. download
umask 077
if [ ! -d "$DATA_DIR" ]; then
  mkdir -p "$DATA_DIR"
  chmod 700 "$DATA_DIR"
elif [ -n "$(find "$DATA_DIR" -maxdepth 0 -perm /077)" ]; then
  note "Warning: other users can enter $DATA_DIR. It will hold signing keys; consider 'chmod 700'."
fi
mkdir -p "$DATA_DIR/downloads"

fetch() { # fetch NAME SHA256
  local name=$1 want=$2 file="$DATA_DIR/downloads/$1" have=''
  if [ -f "$file" ]; then have=$(sha256sum "$file" | awk '{print $1}'); fi
  if [ "$have" != "$want" ]; then
    note "Downloading $name"
    curl --fail --silent --show-error --location --proto '=https' --tlsv1.2 \
      --output "$file.part" "$RELEASE_URL/$name"
    have=$(sha256sum "$file.part" | awk '{print $1}')
    if [ "$have" != "$want" ]; then
      rm -f "$file.part"
      die "checksum mismatch for $name. Expected $want, got $have. Nothing was installed."
    fi
    mv -f "$file.part" "$file"
  fi
  note "$name: SHA-256 matches the pinned release value."
}

say "Getting Ariadne Mark SDK $SDK_VERSION"
fetch "$SOURCE_ARCHIVE" "$SOURCE_SHA256"
fetch "$SAMPLE_ARCHIVE" "$SAMPLE_SHA256"

# ---------------------------------------------------------------- 3. build
WORK=$(mktemp -d "$DATA_DIR/build.XXXXXX")
cleanup() { case "$WORK" in "$DATA_DIR"/build.*) rm -rf "$WORK" ;; esac; }
trap cleanup EXIT

tar -xzf "$DATA_DIR/downloads/$SOURCE_ARCHIVE" -C "$WORK"
tar -xzf "$DATA_DIR/downloads/$SAMPLE_ARCHIVE" -C "$WORK"

say 'Building the local SDK image (the first build compiles FFmpeg and can take a while)'
# BuildKit's default attestation records the build time, so without this switch a
# fully cached rebuild gets a new image ID and rewrites the configuration. The tag
# keeps 'docker image prune' away from the image and gives the ID that this Docker
# accepts: --iidfile can hold the config digest, which the containerd store rejects.
IMAGE_TAG="ariadne-comfy-local:$SDK_VERSION"
BUILDX_NO_DEFAULT_ATTESTATIONS=1 \
  docker build --platform linux/amd64 --tag "$IMAGE_TAG" "$WORK/ariadne_mark-$SDK_VERSION"
IMAGE=$(docker image inspect --format '{{.Id}}' "$IMAGE_TAG")
case "$IMAGE" in
  sha256:????????????????????????????????????????????????????????????????) ;;
  *) die "Docker did not report an image ID (got '$IMAGE')." ;;
esac
note "Image: $IMAGE_TAG ($IMAGE)"

# ------------------------------------------------------------------ 4. kit
KIT="$DATA_DIR/kit-b2"
if [ -f "$KIT/config/kit.json" ]; then
  say 'Keeping your existing kit'
  note "$KIT already exists. Its keys and records were not touched."
else
  say 'Creating a development kit'
  docker run --rm --network none --user "$(id -u):$(id -g)" \
    -v "$DATA_DIR:/data" "$IMAGE" kit init /data/kit-b2 --development \
    --publisher "$PUBLISHER" --system 'ComfyUI' --system-version '1'
  [ -f "$KIT/config/kit.json" ] || die 'the SDK did not create the kit.'
  note "Kit: $KIT (development identity, publisher \"$PUBLISHER\")"
fi

# --------------------------------------------------------------- 5. config
say 'Writing the adapter configuration'
CONFIG_DIR=$(dirname "$CONFIG_FILE")
if [ ! -d "$CONFIG_DIR" ]; then
  mkdir -p "$CONFIG_DIR"
  chmod 700 "$CONFIG_DIR"
fi
ARIADNE_SETUP_KIT=$KIT ARIADNE_SETUP_IMAGE=$IMAGE ARIADNE_SETUP_CONFIG=$CONFIG_FILE python3 - <<'PY'
import json, os
config = {
    "schema_version": 1,
    "kit_directory": os.environ["ARIADNE_SETUP_KIT"],
    "runner": {"kind": "docker", "command": ["docker"],
               "image": os.environ["ARIADNE_SETUP_IMAGE"], "network": "none"},
    "timeout_seconds": 900,
}
target = os.environ["ARIADNE_SETUP_CONFIG"]
with open(target + ".part", "w") as handle:
    json.dump(config, handle, indent=2)
    handle.write("\n")
PY
if [ -f "$CONFIG_FILE" ] && ! cmp -s "$CONFIG_FILE" "$CONFIG_FILE.part"; then
  backup="$CONFIG_FILE.before-$(date -u +%Y%m%dT%H%M%SZ)"
  cp -p "$CONFIG_FILE" "$backup"
  note "Previous configuration kept as $backup"
fi
mv -f "$CONFIG_FILE.part" "$CONFIG_FILE"
chmod 600 "$CONFIG_FILE"
note "Configuration: $CONFIG_FILE"

# ------------------------------------------------------- 6. ComfyUI pieces
if [ -n "$COMFY_PYTHON" ]; then
  say "Installing the node's Python requirement"
  "$COMFY_PYTHON" -m pip install -r "$NODE_DIR/requirements.txt"
fi

SAMPLE_COPIED=0
if [ -n "$COMFY_DIR" ] && [ -d "$COMFY_DIR/input" ]; then
  if [ ! -e "$COMFY_DIR/input/ariadne-unmarked.png" ]; then
    install -m 644 "$WORK/ariadne-samples/input.png" "$COMFY_DIR/input/ariadne-unmarked.png"
  fi
  SAMPLE_COPIED=1
fi

# ------------------------------------------------------------------- done
say 'Setup finished. Next:'
step=1
if [ -z "$COMFY_PYTHON" ]; then
  note "$step. With the Python that launches ComfyUI, run:"
  note "     python -m pip install -r \"$NODE_DIR/requirements.txt\""
  step=$((step + 1))
fi
if [ "$CONFIG_FILE" = "$DEFAULT_CONFIG_FILE" ]; then
  note "$step. Start ComfyUI as '$(id -un)'. The node finds its configuration by itself."
else
  note "$step. Start ComfyUI from a terminal where this is set:"
  note "     export ARIADNE_COMFY_CONFIG=\"$CONFIG_FILE\""
fi
step=$((step + 1))
if [ "$SAMPLE_COPIED" -eq 1 ]; then
  note "$step. Drop examples/image-workflow.json onto the canvas and run it."
else
  note "$step. Copy ariadne-samples/input.png from $DATA_DIR/downloads/$SAMPLE_ARCHIVE"
  note "     into ComfyUI/input as ariadne-unmarked.png, then run examples/image-workflow.json."
fi
step=$((step + 1))
note "$step. Upload the exported PNG to https://ariadnemark.xyz/verify/ and compare the ID with its receipt."
printf '\nThis is a development kit: outputs carry a valid development signature, not a trusted publisher identity.\n'
