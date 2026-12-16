# Local PNG prototype for ComfyUI

Use a trusted single-user Linux workstation with a development kit. This branch tests one newly generated RGB image (256–4096 pixels per side). Existing file provenance, batches, video and production signing are outside this experiment.

```text
ComfyUI IMAGE ─┬─ Save Image ─────────── original PNG
               └─ AriadneLocalPNG ── Unix socket ── operator service ── SDK kit
                      └─ signed.png + signed.png.receipt.json + preview
```

## Try it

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

The only workflow input is IMAGE. The client sends a fixed header (RGB1, unsigned 16-bit width and height in network order), exactly three bytes per pixel and EOF. It cannot choose an endpoint, an executable, a filename or signing options. The service serializes exports and calls the existing [operator bridge](../bridge.py) for each job. It returns PNG bytes and a four-field receipt summary. The client checks the length, PNG dimensions, SDK version, registration flag, ID and file hash before publishing the pair. Invalid responses fail the node. The independent Save Image branch can still write its own ordinary PNG.

The socket is `~/.ariadne-comfy-local/export.sock` (0600 inside 0700). No TCP port is opened by this service. Any process running as the same user can request exports and may have the same filesystem access. The split separates responsibilities and does not sandbox untrusted custom nodes. Keep the queue private and use only test credentials. A hard kill may leave a stale socket. Confirm the process is gone before removing a stale socket.

## Reproduce the checks

From this checkout run `python -m unittest discover -s tests -v` and `python -m unittest prototype.test_protocol -v`. For the queue test, run `venv/bin/python src/prototype/qualify.py` from a fresh lab directory with this checkout at `src/`, ComfyUI 0.45.0 at `ComfyUI/` with the client installed, a development Docker configuration at `private/adapter.local.json`, the fixture in `ComfyUI/input/ariadne-unmarked.png`, and the ComfyUI commit recorded in `commit.txt`. The harness starts its own processes, needs an unused localhost port 8196, and saves queue histories, media, receipts and verifier reports under `evidence/`. Use the standard ComfyUI working directories. The UI graph can be inspected separately.

The normal Registry package excludes this prototype. No Registry review or approval is implied.
