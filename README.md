# Ariadne Mark for ComfyUI

> **Experimental branch** · For the single-image local service follow [the prototype guide](prototype/README.md). Install only its client folder in ComfyUI. The instructions below describe the original adapter.

Export AI-generated images and video with **invisible watermarks, signed C2PA provenance and a verification receipt**. Free, open-source nodes using your own Ariadne SDK kit.

```text
Your image generator → Export Images with Ariadne → marked PNG files + receipts
Your frames → Create Video → Export Video with Ariadne → marked MP4 + receipt
Your final saved PNG/JPEG/MP4 → Mark Saved File with Ariadne
```

The adapter uses the **Ariadne Mark 0.7.3b2** SDK in an isolated process. It does not install another Torch, replace ComfyUI's dependencies, change watermark algorithms, download models at execution time, or upload media to an Ariadne service.

## Installation status

**Adapter 0.1.1** uses the SDK **0.7.3b2** and can be installed from this source checkout. Comfy Registry still lists **0.1.0** as **Flagged**. That version requires the older SDK **0.7.3a4**. The Manager applies its own security policy. The 16 November tests apply to the Registry package only. [Comfy Registry](https://registry.comfy.org/nodes/ariadne-mark-nodes) · [Registry 0.1.0 test results](https://ariadnemark.xyz/assets/comfyui/qualification.json)

**[Check a real ComfyUI export in your browser](https://ariadnemark.xyz/verify/?sample=comfyui&utm_source=github&utm_medium=referral&utm_campaign=comfyui&utm_content=readme)** — click **Check file**. The PNG from the two-output workflow below should return watermark ID `014dbc9eb148720e`. Its C2PA signature and file binding validate. The sample uses a development certificate, so the issuer is untrusted. No installation is needed for this check.

The tested environment is **ComfyUI 0.45.0 on Linux x86-64 with CPU marking**. The adapter uses Comfy's native V3 extension API and the Docker runner requests `linux/amd64`.

![Image export completed in ComfyUI](assets/comfy-export-completed.png)

## Keep an ordinary PNG and a signed copy

Download [the two-output workflow JSON for this version](examples/keep-original-and-sign.json) and drop it onto the ComfyUI canvas with the adapter installed and the kit configured. Choose your image in **Load Image**, then run the workflow once.

| Output | Node | Where to look |
| --- | --- | --- |
| Ordinary PNG of the final pixels | Save Image | `output/original_*.png` |
| Watermarked PNG with signed Content Credentials | Export Images with Ariadne | `output/ariadne/signed_*/`, alongside its receipt |

In your own graph, connect the output of your last upscaler or image edit to both nodes. **Save Image** writes a new PNG from those pixels. To keep the exact bytes of an existing file, keep that file and use **Mark Saved File with Ariadne** on it. [Download the signed PNG from this workflow](https://raw.githubusercontent.com/ariadne-mark/ComfyUI-Ariadne-Mark/main/examples/keep-original-and-sign-output.png) and upload it to [Verifier](https://ariadnemark.xyz/verify/). The development-signed example returns watermark ID `014dbc9eb148720e`.

## Install and connect your SDK kit

Use Linux x86-64, Docker Engine and at least 10 GiB of free disk space. The Docker commands below assume your terminal user can run Docker and that you run ComfyUI under that user.

1. Install ComfyUI with its [official instructions](https://docs.comfy.org/installation/manual_install). Stop ComfyUI before adding the node. Clone this repository into `ComfyUI/custom_nodes/ComfyUI-Ariadne-Mark` or place this source checkout there. Install its `requirements.txt` with the Python environment that launches ComfyUI. When upgrading, keep just one copy of the node directory.
2. Download the source archive, `SHA256SUMS`, `BUNDLE_SHA256SUMS` and the sample archive from the [SDK 0.7.3b2 release](https://github.com/ariadne-mark/ariadne-mark/releases/tag/v0.7.3b2). The sample archive keeps its historical filename, `ariadne-mark-samples-0.7.3a4.tar.gz`. Check the source archive and sample archive against the release checksums, extract them and build the local image.

   ```sh
   sha256sum --ignore-missing -c SHA256SUMS
   sha256sum --ignore-missing -c BUNDLE_SHA256SUMS
   tar -xzf ariadne_mark-0.7.3b2.tar.gz
   tar -xzf ariadne-mark-samples-0.7.3a4.tar.gz
   docker build --platform linux/amd64 --iidfile ariadne-image.id ariadne_mark-0.7.3b2
   ```

3. Create a new development kit in a private directory outside ComfyUI. Use the image ID in `ariadne-image.id` to configure the node.

   ```sh
   IMAGE=$(cat ariadne-image.id)
   KIT_PARENT="$HOME/.local/share/ariadne-comfy"
   install -d -m 700 "$KIT_PARENT"
   docker run --rm --network none --user "$(id -u):$(id -g)" \
     -v "$KIT_PARENT:/data" "$IMAGE" kit init /data/kit-b2 --development \
     --publisher 'Example Studio' --system 'ComfyUI' --system-version '1'
   ```

4. Copy `ariadne-comfy.example.json` to a private location. Set `kit_directory` to the absolute path of `kit-b2` and `runner.image` to the image ID. Set `ARIADNE_COMFY_CONFIG` to the absolute path of this configuration file before starting ComfyUI. For an existing deployment, keep the original kit and follow the SDK upgrade guidance for your data and signing identity. [SDK kit guide](https://ariadnemark.xyz/docs/deployment-kit/)

For the first run, extract `ariadne-samples/input.png` and save it as `ComfyUI/input/ariadne-unmarked.png`. Open `examples/image-workflow.json` on the canvas. For MP4, the [video example](examples/README.md) uses the same image to create a short clip. Upload the exact saved PNG or MP4 to the [public Verifier](https://ariadnemark.xyz/verify/) and compare the recovered ID with `token` in the receipt. A development kit produces a valid development signature. The public Verifier reports the issuer's trust separately.

The Docker command is an operator-owned array, usually `["docker"]`. It uses an already-installed image, does not pull, exposes no ports or Docker socket, and mounts only the kit. The existing SDK production credential/TSA rules apply. `network: "none"` is suitable for development; explicitly provision `bridge` and production TSA access when required. Verify the image's release provenance; an arbitrary local image ID is not independent publisher authentication.

For an already qualified, separate Linux SDK environment, use:

```json
{
  "schema_version": 1,
  "kit_directory": "/absolute/private/path/to/ariadne-kit",
  "runner": {"kind": "cli", "command": ["/absolute/sdk-venv/bin/ariadne"]},
  "timeout_seconds": 900
}
```

SDK models, signer material, timestamps and registry stay in the kit. This plugin does not issue production certificates or enroll a C2PA product. A development kit produces development-signed outputs.

## Use the nodes

| Node | Connect | Result |
| --- | --- | --- |
| Export Images with Ariadne | A batch of final generated `IMAGE` tensors | Exact marked PNGs with native previews and receipts |
| Export Video with Ariadne | Native `Create Video`, codec `none`, 8-bit sRGB | A visually marked, signed MP4 and video preview |
| Mark Saved File with Ariadne | Final PNG/JPEG/MP4 in Comfy input/output | A new marked file; original bytes reach the SDK unchanged |

Video profiles are **Economy5s (default), Economy2s and Resilient**. SDK trade-offs remain unchanged. The video node marks visual frames; `original` audio means non-synthetic source audio, not generated speech/music. Unsupported synthetic-audio workflows are rejected by the SDK.

For an encoded/file-backed native `VIDEO`, save the final rendition first and use **Mark Saved File**. This avoids silently stripping known upstream Content Credentials during a re-encode. The tensor nodes target your own new generated outputs; use the underlying SDK's supported altered-content workflow for editing existing signed media.

Place all crops, resizing, color conversion and encoding **before** marking. These are terminal export nodes: `files_json` describes the saved artifacts, and the UI downloads their exact bytes. They intentionally do not return an `IMAGE` tensor that a later Save Image node could re-save without C2PA.

`created_at_utc` accepts an actual earlier generation time with timezone. Blank records this node's final-rendition materialization time; the adapter does not infer model execution time. A filename prefix uses up to 64 letters, digits, underscores or hyphens.

## Files, failures and resource use

Outputs live under `ComfyUI/output/ariadne/<prefix>_<job>/` with `.receipt.json` and an `export.json` index. The adapter waits for a successful SDK batch and checks each receipt/hash before publishing that directory. Missing configuration, SDK failure, timeout or a changed output raises an error: there is no original-file fallback.

One isolated SDK process handles the image batch. Models are reused **within that batch**, not across separate node executions; do not apply resident-worker SDK timings to a cold node call. The Docker runner is bounded to 2 CPU/4 GiB, with a configurable 10–3600 s deadline. No Comfy model/GPU configuration is modified. Concurrent use of the same kit returns a busy error after five seconds rather than launching overlapping exporters.

Generated inputs and successful intermediate media are removed; the kit registry/manifests persist. Private job logs and failed SDK outputs remain under the kit for operator troubleshooting and retention. Apply your own cleanup policy to those adapter-owned jobs; never remove signing keys or registry state as a cache cleanup.

## Verify an output

Download the exact PNG/MP4 from the node, then use the [Ariadne verifier](https://ariadnemark.xyz/docs/verifier-registry/) or a standard C2PA reader. An image preview is not the signed artifact. [Inspect evidence and measured mode trade-offs](https://ariadnemark.xyz/evidence/robustness/).

## Examples, catalogue and contributing

`examples/` contains API workflows and a UI workflow for an image export. Replace the sample loader with your generator. No large generation model is required for the included verification smoke workflows.

[Registry package](https://registry.comfy.org/nodes/ariadne-mark-nodes) · [Publisher](https://registry.comfy.org/publishers/ariadne-mark) · [Publishing run](https://github.com/ariadne-mark/ComfyUI-Ariadne-Mark/actions/runs/43841364387).

Version 0.1.0 uses the same qualified node implementation recorded in `qualification/source-hashes.json`. The Registry source commit is `6a118f960cef359ab2e8e23845e45d51c4f67dc6`; subsequent GitHub documentation changes do not replace that immutable package. Registry availability is not a Comfy Cloud compatibility qualification.

Maintainers publish deliberately using the manual **Publish Comfy Registry** GitHub workflow. The scoped publisher key is stored as the repository secret `REGISTRY_ACCESS_TOKEN`; it is never put into node widgets, workflows, command-line arguments or source files.

Report reproducible integration issues via GitHub, including node/SDK/Comfy versions and sanitized logs. See the SDK for format limits and legal implementation guidance. Tools support compliance work; the plugin is not legal certification.

## License

Apache-2.0 for this adapter. ComfyUI, the separately installed SDK and model components retain their own licences. No model weights or SDK binaries are redistributed here.
