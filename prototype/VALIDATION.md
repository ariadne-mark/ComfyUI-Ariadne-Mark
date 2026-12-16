# Local PNG prototype · 16 December 2026

Tested on a clean Linux x86-64 CPU installation of ComfyUI 0.45.0 (`989d93d0d968e704c589ce0146bb18c77f6b50cc`). The 36 SDK Python sources in the offline container matched the release source archive for 0.7.3b2. A new development kit was initialized for this experiment.

The original bridge passed 10 tests. Six additional protocol tests passed. Two queue runs completed, first from source and then with the client unpacked from ZIP. The ZIP contained three Python files and the license. SHA-256 of the tested ZIP was `859c7c25f7ee8cbf2277718e26c307e80370856d770268d664830c7253a505d2`.

| Final queue check | Outcome |
| --- | --- |
| Service absent | Expected error, no signed file |
| Service running | PNG and receipt in 5.028 s, token `014d38df22937dec` |
| Service stopped | Expected error, no signed file |
| Service restarted | PNG and receipt in 5.021 s, token `014dc79880bc1a65` |

For each successful request, bytes downloaded through ComfyUI matched the file and receipt hash. A fresh offline SDK container received only the PNG and recovered both IDs independently. Both signatures and asset bindings were valid. The development issuer was untrusted. The ordinary Save Image control returned no token and no valid signature.

The graph was run via the queue API. Canvas JSON connections were checked against the API graph. No interactive canvas test, model inference, video, production credentials or Registry submission was part of this run. Times include queue polling and describe this fixture only. The client source was checked for the previous process-launch and config access patterns. Only Comfy can decide Registry acceptance.


## Resident container

The same clean ComfyUI 0.45.0 setup and a new development kit were used to verify the local image. The service reached readiness in 3.708 s with the image already present. The SDK model loaded once. Two 512 × 320 exports took 0.589 s and 0.521 s inside the service. The measured queue times were 1.007 s and 1.005 s including status polling.

A separate offline SDK process recovered both IDs and verified both development signatures and file bindings. The ordinary PNG produced no watermark ID. Both requests without the service failed and returned no signed preview. The complete receipts were present in the private local registry. SIGTERM stopped the service and removed its socket.

Image ID `sha256:c4172ef5233b1adb4024397a8428f290fe2ed4d564f54f006bb4de8e72250f19`. The test covers Linux x86-64 with Docker Engine and the PNG workflow using a synthetic fixture.


## Simultaneous requests

Two overlapping requests received separate valid receipt hashes and watermark IDs. In a three-request scenario the original server accepted two and incorrectly reported the service was unavailable to the third client. The updated client waits for an admission response before uploading pixels. With both slots occupied the third request received an explicit busy message. The first two still completed, and a separate offline verifier confirmed the next export's watermark, signature and binding. The run used the real container and a deterministic PNG fixture. The 16 bridge and protocol tests passed.


## PNG pilot image

The Linux x86-64 pilot was tested from its exported Docker archive and the client from its distribution ZIP. All ten image layers were inspected for the excluded video components. A clean ComfyUI 0.45.0 queue exported two 512 × 320 PNGs, both of which recovered their identifiers and passed development C2PA signature and asset binding checks. The bundled offline verification script independently recovered the first export's ID `014d476854a97b89`. The source and notices archives accompany the pilot.


## Local Video 0.1.0

The client-only archive passed the official Comfy CLI validation. The archive has nine files, with their SHA-256 values in `video-qualified.json`. The test installed it on ComfyUI 0.45.0 and loaded the distribution Docker archive. The first-start launcher downloaded the pinned PyAV wheel. The service exported a six-second MP4 and a PNG through the real ComfyUI queue. A separate verifier confirmed both watermark IDs, C2PA signatures and asset bindings. The video sample's recovered ID was `014da4963427b48a`. The service identity was untrusted as expected for development. With the service stopped the workflow returned a clear error and no misleading preview.
