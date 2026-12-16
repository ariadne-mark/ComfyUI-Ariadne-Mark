# Ariadne Local Video for ComfyUI

Watermark an AI-generated MP4 and add signed C2PA Content Credentials from a local ComfyUI graph. The local service uses a development signing identity.

## Start with the included six-second example

1. Download the [Local Video release](https://github.com/ariadne-mark/ComfyUI-Ariadne-Mark/releases/tag/local-video-v0.1.0) and follow its quickstart. You need Linux x86-64, Docker Engine and local ComfyUI. Start the service in its own terminal before running the node.
2. If the node was installed with Manager, use that copy. To install manually, extract the release node ZIP into a single `ComfyUI/custom_nodes/ariadne-local-video` directory and restart ComfyUI. Remove any previous manually installed PNG pilot client to avoid duplicate node names.
3. Put `ariadne-input-video.mp4` in `ComfyUI/input`, open `video-case.json` in ComfyUI, and queue it. ComfyUI saves `signed.mp4` and its receipt together in `output/ariadne_…/`.
4. Match the watermark ID in the receipt against [Ariadne Verifier](https://ariadnemark.xyz/verify/) or use the release's offline verification script. The development issuer appears untrusted.

For your own workflow, connect generated frames to native **Create Video** with codec **none**, then connect **Export MP4 via Ariadne Local**. Use silent SDR video, even dimensions from 256 to 1920 per side, up to 60 seconds and 64 MiB of H.264 input. Use clips you generated for the test. This node creates a new rendition and records the export time. It does not preserve earlier Content Credentials from a file loaded as a fixture.

## What the node does

The extension opens a Unix domain socket in a private, owner-only directory. It sends only the new image pixels or MP4 bytes, then checks the file hash against the receipt. It opens no TCP connection, starts no processes and installs no dependencies. The operator starts the separate container, and the launcher retrieves the pinned upstream PyAV wheel from PyPI on the first run only. Export runs with the container network disabled. For development, the service and node run under the same local account. Use the signing identity only for the pilot.

If the node says the service is busy, retry when the current exports finish. If the service is unavailable, check the service terminal and the Linux launch instructions. Onboarding feedback is welcome in [GitHub Issues](https://github.com/ariadne-mark/ComfyUI-Ariadne-Mark/issues).
