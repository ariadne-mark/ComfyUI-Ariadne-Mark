import json
from pathlib import Path
import tempfile
import uuid

import folder_paths
import numpy as np
from comfy_api.latest import io, ui, InputImpl, Types

from .protocol import export_rgb, export_mp4, size, MAX_VIDEO_INPUT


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
        return publish(png, receipt, "signed.png")


class AriadneLocalVideo(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="AriadneLocalVideo", display_name="Export MP4 via Ariadne Local",
            description=("Send a newly generated silent SDR video to the separately started Ariadne Local Video service. "
                         "Connect native Create Video with codec none. Saves a marked MP4 and receipt."),
            category="Ariadne Mark", is_output_node=True,
            inputs=[io.Video.Input("video")], outputs=[io.String.Output("receipt_json")],
        )

    @classmethod
    def fingerprint_inputs(cls, **kwargs):
        return float("nan")

    @classmethod
    def execute(cls, video):
        if not isinstance(video, InputImpl.VideoFromComponents):
            raise ValueError("Connect freshly generated frames through Create Video with codec none")
        width, height = video.get_dimensions()
        if any(n < 256 or n > 1920 or n % 2 for n in (width, height)):
            raise ValueError("Video needs even dimensions between 256 and 1920")
        if video.get_duration() > 60 or video.get_frame_count() > 3600:
            raise ValueError("Use a video up to 60 seconds and 3600 frames")
        if video.get_bit_depth() != 8 or video.get_color_space() != "sRGB":
            raise ValueError("Export a video with 8-bit SDR in sRGB")
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "generated.mp4"
            video.save_to(str(source), format=Types.VideoContainer.MP4, codec=Types.VideoCodec.H264, metadata=None)
            if source.stat().st_size > MAX_VIDEO_INPUT:
                raise ValueError("Input MP4 exceeds 64 MiB")
            marked, receipt = export_mp4(source.read_bytes())
        return publish(marked, receipt, "signed.mp4")


def publish(media, receipt, filename):
    report = json.dumps(receipt, indent=2)
    root = Path(folder_paths.get_output_directory()).resolve()
    folder = "ariadne_" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(dir=root, prefix=".ariadne-") as tmp:
        stage = Path(tmp)
        (stage / filename).write_bytes(media)
        (stage / (filename + ".receipt.json")).write_text(report + "\n")
        stage.rename(root / folder)
    saved = ui.SavedResult(filename, folder, io.FolderType.output)
    preview = ui.PreviewVideo([saved]) if filename.endswith(".mp4") else ui.SavedImages([saved])
    return io.NodeOutput(report, ui=preview)
