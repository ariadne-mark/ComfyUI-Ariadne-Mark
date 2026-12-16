# Local service for ComfyUI

The MP4 workflow, client package and setup steps are in [Ariadne Local Video](video-package/README.md). The initial PNG-only prototype is documented below.

Use a trusted single-user Linux workstation with a development kit. This branch tests one newly generated RGB image (256–4096 pixels per side). Existing file provenance, batches, video and production signing are outside this experiment.

```text
ComfyUI IMAGE ─┬─ Save Image ─────────── original PNG
               └─ AriadneLocalPNG ── Unix socket ── operator service ── SDK kit
                      └─ signed.png + signed.png.receipt.json + preview
```

## Run the development container on Linux

Install only [the client directory](ariadne_local) as `ComfyUI/custom_nodes/ariadne_local`. Run the service as the same non-root Linux user who runs ComfyUI, with a native Docker Engine. From this checkout, pass the loaded image tag or ID to the launcher:

```sh
sh prototype/run-local.sh ariadne-comfy-local:resident-20261216
```

The launcher mounts `~/.ariadne-comfy-local` for the Unix socket and `~/.local/share/ariadne-comfy-local` for the private kit. The container creates its own development signing identity on first launch and reuses it on later launches. It preloads the SDK image watermark model once. The output in ComfyUI includes a short receipt. The full receipt is stored in the private SDK registry. Use only generated test images or synthetic fixtures. This endpoint receives pixels and records the export time, so it cannot determine the original generation time or carry forward any existing Content Credentials. The test issuer must remain untrusted.

After the service reports readiness, start ComfyUI and run [the PNG workflow](keep-original-and-sign.json). Validate the exported file and match its watermark ID to the receipt. The container is offline and exposes no ports. Stop it with Ctrl+C to clean up the socket.

### Build the test image

The tested image is retained on the Ariadne test stand. To rebuild, take a verified Linux x86-64 SDK 0.7.3b2 runtime image built from the checked release source. Tag that local image as `ariadne-comfy-base:0.7.3b2-test` and build the small service layer:

```sh
docker build --pull=false --network none --build-arg ARIADNE_SDK_IMAGE=ariadne-comfy-base:0.7.3b2-test \
  -t ariadne-comfy-local:resident-20261216 prototype
```

The runtime image includes FFmpeg and PyAV components. See [the SDK's third-party notices](https://github.com/ariadne-mark/ariadne-mark/blob/v0.7.3b2/THIRD_PARTY.md) before distributing the combined image.

## PNG pilot distribution

The separate [pilot Dockerfile](Dockerfile.pilot) produces a Linux x86-64 image on the pinned Python base without FFmpeg, PyAV, x264 or x265. It reuses the tested SDK Python runtime and TrustMark model. It links OpenMP against Debian `libgomp1=14.2.0-19`. Obtain the amd64 package from Debian's signed trixie package index and place it at `prototype/libgomp1.deb` in the disposable build context. The Dockerfile checks its SHA-256.

```sh
docker build --pull=false --network none -f prototype/Dockerfile.pilot \
  -t ariadne-comfy-local:png-pilot-20261216 prototype
```

The handoff uses a `docker save` archive, a client-only ZIP, this branch's workflow, a synthetic fixture, and the corresponding-source and notices archives. Load the image and use the supplied launcher and offline verification script. The original operator image includes video dependencies and has a separate license inventory.

## Try the original host-process prototype

1. Keep this checkout **outside** ComfyUI. Follow steps 2–3 of [the SDK kit setup](../README.md#install-and-connect-your-sdk-kit) for SDK 0.7.3b2. Put a private copy of [the configuration](../ariadne-comfy.example.json) outside ComfyUI. Set the absolute kit path, pinned Docker image ID, network `none`, and `timeout_seconds` to 120. Use the default ComfyUI input, output and temp directories.
2. Copy only [ariadne_local](ariadne_local) to `ComfyUI/custom_nodes/ariadne_local`. Do not install the entire repository. The client relies on packages already present in ComfyUI. It has no SDK or Docker dependency.
3. Run the service once in its own terminal from the root of this checkout. Its Python environment needs Pillow and filelock. The tested setup used a Python 3.12 interpreter with ComfyUI's dependencies. Use the same Linux account and home directory for both processes.

```sh
ARIADNE_COMFY_CONFIG=/absolute/private/adapter.local.json \
  python -m prototype.service --comfy-root /absolute/path/to/ComfyUI
```

4. Start ComfyUI separately on loopback without the service environment variable. Drag [the two-output workflow](keep-original-and-sign.json) onto the canvas, select a test PNG, and queue it. For API callers use [image-api.json](image-api.json) as the `prompt` field with `ariadne-unmarked.png` in the input directory.
5. Compare the ordinary Save Image output with `output/ariadne_<id>/signed.png`. Check the signed file in a separate verifier and match its watermark ID to the receipt's `token`. A development signature has an untrusted issuer. Stop the service with Ctrl+C.

## Review boundary

The only workflow input is IMAGE. The client sends a fixed header (RGB2, unsigned 16-bit width and height in network order) and waits for admission. It sends exactly three bytes per pixel and EOF after the service accepts. Update the prototype client and container together. The services also accept the original RGB1 client. It cannot choose an endpoint, an executable, a filename or signing options. Both services serialize SDK exports. The container allows two requests in progress, including one waiting for the SDK. While both slots are occupied, a new RGB2 client receives a busy response before sending pixels and can retry after an export finishes. The container reuses one SDK directly. The original host process calls the [operator bridge](../bridge.py) for each job. It returns PNG bytes and a four-field receipt summary. The client checks the length, PNG dimensions, SDK version, registration flag, ID and file hash before publishing the pair. Invalid responses fail the node. The independent Save Image branch can still write its own ordinary PNG.

The socket is `~/.ariadne-comfy-local/export.sock` (0600 inside 0700). No TCP port is opened by this service. Any process running as the same user can request exports and may have the same filesystem access. The split separates responsibilities and does not sandbox untrusted custom nodes. Keep the queue private and use only test credentials. After a hard kill, the container checks for a stale socket while holding an exclusive lock. For the original host process, confirm it has stopped before removing a stale socket.

## Reproduce the checks

From this checkout run `python -m unittest discover -s tests -v` and `python -m unittest prototype.test_protocol -v`. For the queue test, run `venv/bin/python src/prototype/qualify.py` from a fresh lab directory with this checkout at `src/`, ComfyUI 0.45.0 at `ComfyUI/` with the client installed, a development Docker configuration at `private/adapter.local.json`, the fixture in `ComfyUI/input/ariadne-unmarked.png`, and the ComfyUI commit recorded in `commit.txt`. To qualify the resident container instead, use `venv/bin/python src/prototype/qualify.py --resident` with the built service image ID in `resident-image.id` and the SDK verifier image ID in `verifier-image.id`. The harness starts its own processes, needs an unused localhost port 8196, and saves queue histories, media, receipts and verifier reports under `evidence/`. Use the standard ComfyUI working directories. The UI graph can be inspected separately.

The normal Registry package excludes this prototype. No Registry review or approval is implied.
