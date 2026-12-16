import json
from pathlib import Path
import tempfile
import uuid

import folder_paths
import numpy as np
from comfy_api.latest import io, ui

from .protocol import export_rgb, size


class AriadneLocalPNG(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="AriadneLocalPNG", display_name="Export PNG via Ariadne Local",
            description="Send one newly generated RGB image to your local Ariadne service. Save the signed PNG and receipt.",
            category="Ariadne Mark", is_output_node=True,
            inputs=[io.Image.Input("image")], outputs=[io.String.Output("receipt_json")],
        )

    @classmethod
    def fingerprint_inputs(cls, **kwargs):
        return float("nan")

    @classmethod
    def execute(cls, image):
        if image.ndim != 4 or image.shape[0] != 1 or image.shape[-1] != 3:
            raise ValueError("Ariadne Local expects exactly one RGB image")
        height, width = image.shape[1:3]
        size(width, height)
        rgb = image[0].detach().cpu().numpy()
        if not np.isfinite(rgb).all():
            raise ValueError("Image contains invalid pixels")
        pixels = np.rint(np.clip(rgb, 0, 1) * 255).astype(np.uint8).tobytes()
        png, receipt = export_rgb(width, height, pixels)
        report = json.dumps(receipt, indent=2)
        root = Path(folder_paths.get_output_directory()).resolve()
        folder = "ariadne_" + uuid.uuid4().hex
        with tempfile.TemporaryDirectory(dir=root, prefix=".ariadne-") as tmp:
            stage = Path(tmp)
            (stage / "signed.png").write_bytes(png)
            (stage / "signed.png.receipt.json").write_text(report + "\n")
            stage.rename(root / folder)
        saved = ui.SavedResult("signed.png", folder, io.FolderType.output)
        return io.NodeOutput(report, ui=ui.SavedImages([saved]))
