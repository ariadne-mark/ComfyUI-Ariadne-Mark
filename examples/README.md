# Example workflows

## Keep both PNGs

[Check the signed example](https://ariadnemark.xyz/verify/?sample=comfyui&utm_source=github&utm_medium=referral&utm_campaign=comfyui&utm_content=examples) in your browser. Click **Check file** and look for `014dbc9eb148720e` and a development signature.

With the adapter installed and your SDK kit configured, drop [keep-original-and-sign.json](keep-original-and-sign.json) onto the canvas. Choose a file in **Load Image** and run once. **Save Image** writes a fresh PNG. **Export Images with Ariadne** writes a marked PNG and a receipt. Compare the ID from your own signed PNG with its receipt.

## SDK sample workflows

- `image-workflow.json`: open/drag into the ComfyUI canvas.
- `image-api.json`: submit as the `prompt` property to `/prompt`.
- `video-api.json`: procedural image-to-video smoke workflow; change `video_profile` to any of the three supported modes.
- `saved-file-api.json`: final-file integration without re-encoding the source first.

The loader filenames refer to the unmarked `input.png`/`input.mp4` in the [SDK sample archive](https://github.com/ariadne-mark/ariadne-mark/releases/download/v0.7.3b2/ariadne-mark-samples-0.7.3a4.tar.gz). Put them in ComfyUI/input as `ariadne-unmarked.png` and `ariadne-unmarked.mp4`. Replace the fixture loader with your actual generator for use in your own pipeline. No model weights are included.

These deterministic fixtures make no claim that a generative model produced the test input. The qualification uses a development kit.
