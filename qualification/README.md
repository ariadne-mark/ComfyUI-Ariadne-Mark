# Server qualification

## Adapter 0.1.0 · 16 November 2026

ComfyUI 0.45.0 (`989d93d0d968e704c589ce0146bb18c77f6b50cc`), Linux x86-64 CPU; exact SDK 0.7.3a4 image recorded in `validation.json`.

- 10 bridge tests passed, including partial batch failure, wrong receipt, private-path protection and process-group termination on timeout.
- 10 real Comfy queue cases met their expected outcomes: seven successful workflows (eight files) and three expected failures.
- All three video profiles were exported through the visual watermark SDK.
- Every file fetched through Comfy's `/view` matched its SDK receipt hash.
- A separate SDK process recovered each expected watermark ID and validated its development C2PA signature without receiving an expected ID.

Fixtures were deterministic procedural inputs; no generation model weights were loaded. This is a functional integration test, not a production-identity qualification or a throughput benchmark. Node execution includes SDK startup; it does not inherit resident-worker timing claims.

The first independent-verification harness used a container UID that could not read the owner-private output folder. It was corrected to use the file owner's UID, then resumed from the same exported artifacts; permissions were not widened and media were not regenerated.

Registry publishing is not part of this report. Public listing requires an authenticated publisher account and Registry acceptance.

The supplied image UI workflow was also imported and run through the real browser interface: job completed with a native saved-image preview. `source-hashes.json` identifies the exact server-qualified node implementation.

A final packaging invocation used pytest without Comfy on its import path and failed collection before running tests. The documented unittest command was then repeated successfully (10/10). Native Comfy registration and actual queue/UI execution passed independently.


## Adapter 0.1.1 · 10 December 2026

See [the 0.1.1 validation record](validation-0.1.1.json). A new ComfyUI
0.45.0 installation ran on Linux x86-64 with CPU wheels. The SDK container
was built from the released 0.7.3b2 source archive after checking its digest
and the digest of the deterministic sample archive.

The bridge suite passed 10 tests. The real ComfyUI queue exported a PNG, MP4
using each of the three video profiles, and a saved MP4. Files downloaded
through ComfyUI matched their receipts. The hosted Verifier independently
recovered each expected watermark ID and reported a valid C2PA signature
and asset binding. All uploads used development identities and deterministic
fixtures.

The first-export timing is one measured server run. The setup used parallel
downloads and the host's existing Docker cache. The measurements include
neither a manual browser install nor public Registry review.
At that release `source-hashes.json` identified the qualified 0.1.1 implementation.

## Adapter 0.1.2 · 24 December 2026

See [the 0.1.2 validation record](validation-0.1.2.json). The adapter now
reads `~/.config/ariadne-comfy/config.json` when `ARIADNE_COMFY_CONFIG` is not
set. `nodes.py` and `__init__.py` are unchanged from 0.1.1.

The node was cloned into a ComfyUI 0.45.0 installation on Linux x86-64 with CPU
wheels. `scripts/setup.sh` built the SDK image, created a development kit and
wrote the configuration in a home directory that had none. The build reused
the host's Docker cache. ComfyUI was then started without the variable.

- 14 bridge tests passed. Four cover the default path: it is found without
  the variable, the variable overrides it, a relative `XDG_CONFIG_HOME` is
  ignored, and the file cannot live in a folder that ComfyUI serves.
- The real ComfyUI queue exported a PNG, an MP4 with each of the three video
  profiles and a saved MP4 from the default path.
- With no file at the default path, a PNG exported through the variable.
- With neither, and with an image ID that Docker does not have, the job failed
  and published nothing.

All six files downloaded through ComfyUI matched their receipts. A separate
offline SDK container, given only the exported file, and the hosted Verifier
each recovered the expected watermark ID and reported a valid C2PA signature
and asset binding. All files used development identities and deterministic
fixtures.

At that release `source-hashes.json` identified the qualified 0.1.2 implementation.

## Adapter 0.1.3 · 24 December 2026

See [the 0.1.3 validation record](validation-0.1.3.json). The runner now gets
an explicit list of environment variables, and ComfyUI's output folder gets a
short receipt. The full SDK receipt stays in the private kit. `nodes.py` and
`__init__.py` are unchanged from 0.1.1.

A new ComfyUI 0.45.0 installation ran on Linux x86-64 with CPU wheels.
`scripts/setup.sh` ran in a home directory that had no kit or configuration.
The SDK image build reused the host's Docker cache.

- 17 bridge tests passed. Three are new: the short and full receipts, the CLI
  runner's environment and the Docker connection settings.
- The real ComfyUI queue exported a PNG, an MP4 with each of the three video
  profiles and a saved MP4 from the default configuration path, and a PNG
  through `ARIADNE_COMFY_CONFIG`.
- With no configuration, and with an image ID that Docker does not have, the
  job failed and published nothing.
- Each published receipt had only the short field set. Its values matched the
  full receipt in the kit.
- ComfyUI ran with harmless marker values in `HF_TOKEN`,
  `AWS_SECRET_ACCESS_KEY` and `DOCKER_AUTH_CONFIG`. A wrapper recorded the
  environment of all seven Docker calls; no marker reached them.
- The CLI runner was checked with the real SDK inside its container, without
  ComfyUI: `bridge.py` exported a PNG and an MP4 with valid signatures.

All six files downloaded through ComfyUI matched their receipts. A separate
offline SDK container, given only the exported file, and the hosted Verifier
each recovered the expected watermark ID and reported a valid C2PA signature
and asset binding. All files used development identities and deterministic
fixtures. Production signing was not part of this run.

`source-hashes.json` now identifies the qualified 0.1.3 implementation.
