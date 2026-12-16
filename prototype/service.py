"""Operator process. Run from the repository root, outside ComfyUI."""
import argparse
import json
import logging
import os
from pathlib import Path
import signal
import socketserver
import tempfile

from PIL import Image

from bridge import export_job, read_config
from .ariadne_local import protocol as wire


def handle(conn, config):
    conn.settimeout(10)
    tag, width, height = wire.REQUEST.unpack(wire.receive(conn, wire.REQUEST.size))
    if tag != b"RGB1":
        raise ValueError("Unknown request")
    pixels = wire.receive(conn, wire.size(width, height))
    if conn.recv(1):
        raise ValueError("Unexpected request data")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with export_job(config, root, prefix="local", created_at="") as job:
            source = job.inputs / "signed.png"
            Image.frombytes("RGB", (width, height), pixels).save(source)
            job.add(source)
            logging.info("start %s %dx%d", job.id, width, height)
            row, = job.run()
            output = root / row["subfolder"]
            png = (output / "signed.png").read_bytes()
            receipt = json.loads((output / "signed.png.receipt.json").read_bytes())
            wire.check_receipt(png, receipt, width, height)
            # Do not relay private kit paths or additional operator metadata.
            fields = ("sha256", "sdk_version", "registry_recorded", "token")
            summary = json.dumps({k: receipt[k] for k in fields}).encode()
            if len(summary) > wire.MAX_RECEIPT or len(png) > wire.MAX_PNG:
                raise ValueError("Result too large")
            logging.info("verified receipt %s %s", job.id, receipt["sha256"])
    conn.sendall(wire.RESPONSE.pack(b"PNG1", len(summary), len(png)))
    conn.sendall(summary)
    conn.sendall(png)


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            handle(self.request, self.server.config)
        except Exception:
            logging.exception("Request rejected")
            try:
                self.request.sendall(wire.RESPONSE.pack(b"FAIL", 0, 0))
            except OSError:
                pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--comfy-root", required=True, type=Path)
    root = parser.parse_args().comfy_root.resolve(strict=True)
    if not (root / "main.py").is_file():
        parser.error("Expected a ComfyUI checkout")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    os.umask(0o077)
    config = read_config(root / "output", root / "temp", root / "input")
    if config["kit_directory"].is_relative_to(root) or Path(os.environ["ARIADNE_COMFY_CONFIG"]).expanduser().resolve().is_relative_to(root):
        parser.error("Keep the kit and its configuration outside ComfyUI")
    if config["timeout_seconds"] > 120:
        parser.error("Set timeout_seconds to 120 or less for local PNG export")
    path = wire.endpoint(create=True)
    # Never unlink a different process's listener.
    with socketserver.UnixStreamServer(str(path), Handler) as server:
        try:
            path.chmod(0o600)
            server.config = config
            logging.info("Ariadne Local ready")
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
