# Ariadne Mark for ComfyUI

Export AI-generated images and video with **invisible watermarks, signed C2PA provenance and a verification receipt**. Free, open-source nodes that run the Ariadne Mark SDK on your own machine. No media is uploaded to an Ariadne service.

```text
Your image generator → Export Images with Ariadne → marked PNG files + receipts
Your frames → Create Video → Export Video with Ariadne → marked MP4 + receipt
Your final saved PNG/JPEG/MP4 → Mark Saved File with Ariadne
```

## Before you install

| | |
| --- | --- |
| **Works on** | Linux x86-64 with Docker Engine |
| **Not supported yet** | Windows and macOS. Docker Desktop has not been tested. |
| **Disk space** | 10 GiB free |
| **ComfyUI** | Tested with 0.45.0 |
| **GPU** | Not needed. Marking runs on CPU and leaves ComfyUI's models and Torch alone. |
| **Signature** | A development signature out of the box. A trusted publisher identity needs your own certificate. |

**See the result first, with nothing to install.** [Check a real ComfyUI export in your browser](https://ariadnemark.xyz/verify/?sample=comfyui&utm_source=github&utm_medium=referral&utm_campaign=comfyui&utm_content=readme) and click **Check file**. You should see watermark ID `014dbc9eb148720e`, a valid C2PA signature and a valid file binding. The sample uses a development certificate, so the issuer is shown as untrusted.

## Quick start

You need a terminal and a running Docker Engine. You do not need an account, a certificate or a GPU. Stop ComfyUI before you begin.

1. **Get the node.**

   ```sh
   cd ComfyUI/custom_nodes
   git clone https://github.com/ariadne-mark/ComfyUI-Ariadne-Mark
   git -C ComfyUI-Ariadne-Mark checkout --detach ea0294af67407ac4e562a60c5ff18de05b74d4d4
   ```

2. **Run the setup script** from the Python environment that launches ComfyUI.

   ```sh
   bash ComfyUI-Ariadne-Mark/scripts/setup.sh --python "$(command -v python)"
   ```

   It does the rest: gets the SDK, checks it, builds it in Docker and creates a development signing kit. Give the first run time. It took about seven and a half minutes on our 2-vCPU server.

3. **Start ComfyUI** as the same user.

4. **Mark your first image.** [Three steps with pictures](#your-first-marked-image) are below.

Already use ComfyUI Manager? [Install from there](#install-with-comfyui-manager) and run the same script. If anything stops, see [If setup stops](#if-setup-stops).

## Your first marked image

**1. Open the example.** In ComfyUI, open **Templates**. Scroll the list on the left down to **Extensions**, choose the Ariadne Mark folder and open **image-workflow**. The folder is called `ComfyUI-Ariadne-Mark`, or `ariadne-mark-nodes` if you installed through Manager.

![ComfyUI Templates with the Ariadne Mark examples open](assets/first-image-1-open.jpg)

**2. Click Run.** The setup script has already added a sample picture. To mark your own, click **choose file to upload** first. The marked PNG and its receipt appear in `ComfyUI/output/ariadne/`. The two pictures look the same because the watermark is invisible.

![The finished run: the original on the left, the marked picture on the right](assets/first-image-2-run.jpg)

**3. Check it.** Upload that PNG to the [public Verifier](https://ariadnemark.xyz/verify/) and click **Check file**. The watermark ID should match `token` in the receipt.

![The Verifier found the watermark ID and validated the signature and file binding](assets/first-image-3-verify.jpg)

"Development signature; not a production identity" is the expected result here. The signature is valid, but a development kit does not prove who you are.

## Install with ComfyUI Manager

1. Search for `ariadne` and find **Ariadne Mark — Watermark & C2PA Export**. Click the version number on the card, select **Latest stable (0.1.2)** and click **Install** in that list. The blue **Install** button on the card gives you 0.1.3, which the Registry has [flagged and not yet reviewed](#comfy-registry-status).
2. Stop ComfyUI. In the folder that contains `ComfyUI`, and in the Python environment that launches it, run:

   ```sh
   git clone https://github.com/ariadne-mark/ComfyUI-Ariadne-Mark ariadne-setup
   bash ariadne-setup/scripts/setup.sh --comfy-dir ComfyUI --python "$(command -v python)"
   ```

   Keep `ariadne-setup` outside `custom_nodes`, or ComfyUI will find the node twice.
3. Start ComfyUI and [mark your first image](#your-first-marked-image).

## If setup stops

The last line says why. Check that Docker is running, that your user can run `docker info`, and that you have 10 GiB of free disk space. Then run the same command again: it keeps an existing kit and takes seconds once the image is built. Add `--check` to test your machine without changing anything.

Still stuck? [Open an issue](https://github.com/ariadne-mark/ComfyUI-Ariadne-Mark/issues) with the last line, your OS and Docker version. The same steps by hand are under [Manual setup](#manual-setup).

## Before you share files or use real credentials

Both routes above install **0.1.2**, the version that passed Registry review. It has two limits:

- The full receipt goes to the ComfyUI output folder, which can be served over HTTP. Check it before sharing.
- The runner receives ComfyUI's whole environment. Do not keep unrelated tokens or passwords there.

Version 0.1.3 fixes both. The sections below describe 0.1.3.

## Keep an ordinary PNG and a signed copy

Download [the two-output workflow JSON for this version](examples/keep-original-and-sign.json) and drop it onto the ComfyUI canvas with the adapter installed and the kit configured. Choose your image in **Load Image**, then run the workflow once.

| Output | Node | Where to look |
| --- | --- | --- |
| Ordinary PNG of the final pixels | Save Image | `output/original_*.png` |
| Watermarked PNG with signed Content Credentials | Export Images with Ariadne | `output/ariadne/signed_*/`, alongside its receipt |

In your own graph, connect the output of your last upscaler or image edit to both nodes. **Save Image** writes a new PNG from those pixels. To keep the exact bytes of an existing file, keep that file and use **Mark Saved File with Ariadne** on it. [Download the signed PNG from this workflow](https://raw.githubusercontent.com/ariadne-mark/ComfyUI-Ariadne-Mark/main/examples/keep-original-and-sign-output.png) and upload it to [Verifier](https://ariadnemark.xyz/verify/). The development-signed example returns watermark ID `014dbc9eb148720e`.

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

## Verify an output

Download the exact PNG/MP4 from the node, then use the [Ariadne verifier](https://ariadnemark.xyz/docs/verifier-registry/) or a standard C2PA reader. An image preview is not the signed artifact. [Inspect evidence and measured mode trade-offs](https://ariadnemark.xyz/evidence/robustness/).

## Advanced

### Manual setup

The setup script downloads the SDK 0.7.3b2 release, checks it against pinned SHA-256 values, builds the Docker image locally, creates a private development kit outside ComfyUI and writes `~/.config/ariadne-comfy/config.json`. It does not use `sudo` and never replaces an existing kit. The steps below do the same by hand. Use them when you want to inspect each step, or when you already run the SDK elsewhere.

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

4. Copy `ariadne-comfy.example.json` to a private location. Set `kit_directory` to the absolute path of `kit-b2` and `runner.image` to the image ID. Save it as `~/.config/ariadne-comfy/config.json`, or set `ARIADNE_COMFY_CONFIG` to its absolute path before starting ComfyUI. For an existing deployment, keep the original kit and follow the SDK upgrade guidance for your data and signing identity. [SDK kit guide](https://ariadnemark.xyz/docs/deployment-kit/)

For the first run, extract `ariadne-samples/input.png` and save it as `ComfyUI/input/ariadne-unmarked.png`. Open `examples/image-workflow.json` on the canvas. For MP4, the [video example](examples/README.md) uses the same image to create a short clip. Upload the exact saved PNG or MP4 to the [public Verifier](https://ariadnemark.xyz/verify/) and compare the recovered ID with `token` in the receipt. A development kit produces a valid development signature. The public Verifier reports the issuer's trust separately.

### Runner configuration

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

The runner does not inherit ComfyUI's whole environment, which may hold tokens for other services. It gets basic variables such as `PATH` and `HOME`, plus Docker connection settings for the Docker runner, or cache, model and certificate paths for the CLI runner. The exact list is `RUNNER_ENV` in [bridge.py](bridge.py).

SDK models, signer material, timestamps and registry stay in the kit. This plugin does not issue production certificates or enroll a C2PA product. A development kit produces development-signed outputs.

### Comfy Registry status

**27 December 2026.** [Comfy Registry](https://registry.comfy.org/nodes/ariadne-mark-nodes) marks **0.1.2** as **Active** after manual review. Choose this version in the version list in Manager: the blue **Install** button installs 0.1.3. With 0.1.2 installed, Manager still shows an available update, but **Update** keeps 0.1.2. We checked this in Manager 4.2.2. Versions 0.1.3, 0.1.1 and 0.1.0 are flagged. The scanner reported process calls and environment access in 0.1.3. Keep Manager’s security settings enabled. [Test records](qualification/README.md)

The tested environment is **ComfyUI 0.45.0 on Linux x86-64 with CPU marking**. The adapter uses Comfy's native V3 extension API and the Docker runner requests `linux/amd64`. It uses the **Ariadne Mark 0.7.3b2** SDK in an isolated process. It does not install another Torch, change watermark algorithms or download models at execution time. Its one Python requirement is `filelock` 3.x. A fresh ComfyUI 0.45.0 has `filelock` 4, so installing the node replaces it with 3.x. In our test ComfyUI kept working and `pip check` found no conflicts.

### Files, failures and resource use

Outputs live under `ComfyUI/output/ariadne/<prefix>_<job>/` with a short `.receipt.json` for each file and an `export.json` index. ComfyUI serves this folder over HTTP, so the short receipt holds only the watermark ID, asset ID, SHA-256, SDK version, video profile and status flags. The full SDK receipt stays in the private kit under `.comfy-jobs/<job>/receipts/`. The adapter waits for a successful SDK batch and checks each receipt/hash before publishing that directory. Missing configuration, SDK failure, timeout or a changed output raises an error: there is no original-file fallback.

One isolated SDK process handles the image batch. Models are reused **within that batch**, not across separate node executions; do not apply resident-worker SDK timings to a cold node call. The Docker runner is bounded to 2 CPU/4 GiB, with a configurable 10–3600 s deadline. No Comfy model/GPU configuration is modified. Concurrent use of the same kit returns a busy error after five seconds rather than launching overlapping exporters.

Generated inputs and successful intermediate media are removed; the kit registry/manifests persist. Private job logs, full receipts and failed SDK outputs remain under the kit for operator troubleshooting and retention. Apply your own cleanup policy to those adapter-owned jobs; never remove signing keys or registry state as a cache cleanup.

### Examples, catalogue and contributing

`examples/` contains API workflows and a UI workflow for an image export. Replace the sample loader with your generator. No large generation model is required for the included verification smoke workflows.

[Registry package](https://registry.comfy.org/nodes/ariadne-mark-nodes) · [Publisher](https://registry.comfy.org/publishers/ariadne-mark) · [Publishing run for 0.1.0](https://github.com/ariadne-mark/ComfyUI-Ariadne-Mark/actions/runs/43841364387).

Version 0.1.3 was published from commit `ac55301b37992dfed8a8679ecb7d062d54baae09`. Version 0.1.2 was published from commit `ea0294af67407ac4e562a60c5ff18de05b74d4d4`; `qualification/validation-0.1.2.json` records its qualified node files. Version 0.1.1 was published from commit `511012a32d6197a21ea9a448ef75086188d0389f`; `qualification/validation-0.1.1.json` records its qualified node files. Version 0.1.0 was published from `6a118f960cef359ab2e8e23845e45d51c4f67dc6`. Later documentation changes in this repository do not replace those immutable packages. Registry availability is not a Comfy Cloud compatibility qualification.

Maintainers publish deliberately using the manual **Publish Comfy Registry** GitHub workflow. The scoped publisher key is stored as the repository secret `REGISTRY_ACCESS_TOKEN`; it is never put into node widgets, workflows, command-line arguments or source files.

Report reproducible integration issues via GitHub, including node/SDK/Comfy versions and sanitized logs. See the SDK for format limits and legal implementation guidance. Tools support compliance work; the plugin is not legal certification.

## License

Apache-2.0 for this adapter. ComfyUI, the separately installed SDK and model components retain their own licences. No model weights or SDK binaries are redistributed here.
