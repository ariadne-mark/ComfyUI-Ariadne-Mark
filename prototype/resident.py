"""Development-only local PNG signing using one preloaded SDK instance."""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import logging
import os
from pathlib import Path
import signal
import socket
import socketserver
import stat
import tempfile
from threading import BoundedSemaphore, Lock
import time

from PIL import Image

from ariadne_mark import kit
from ariadne_mark.pipeline import SDK
from ariadne_mark.provenance import Action, GenerativeSystem, MediaKind, ProvenanceRecord
from ariadne_mark.registry import Registry
from ariadne_mark.signing import SigningIdentity
from ariadne_mark.watermark import Watermarker

from .ariadne_local import protocol as wire

STATE = Path("/state")
PUBLISHER = "Ariadne Local DEVELOPMENT"
SYSTEM = "ComfyUI test export"


@contextmanager
def exclusive(path):
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another Ariadne instance is already using " + str(path.parent)) from exc
        yield


def development_kit(root):
    if not root.exists():
        kit.initialize(root, publisher=PUBLISHER, system=SYSTEM, system_version="1", development=True)
    if (root / "INIT_INCOMPLETE").exists():
        raise ValueError("Kit initialization was interrupted. Use a fresh development state directory.")
    config, profile = kit.load(root)
    if config["mode"] != "development" or config["timestamp_url"] or config["public_manifests"]:
        raise ValueError("This container only accepts an offline development kit")
    identity = SigningIdentity.from_directory(root / "private/provider", allow_dev=True)
    if not identity.development or profile["publisher"] != PUBLISHER or profile["system"]["name"] != SYSTEM:
        raise ValueError("This container requires its own explicitly marked development identity")
    return config, profile, identity


class Exporter:
    def __init__(self, sdk, profile):
        self.sdk = sdk
        self.profile = profile
        self.lock = Lock()

    def mark(self, pixels, width, height):
        with self.lock, tempfile.TemporaryDirectory() as tmp:
            started = time.monotonic()
            source, output = Path(tmp) / "source.png", Path(tmp) / "signed.png"
            Image.frombytes("RGB", (width, height), pixels).save(source)
            # These are final generated pixels supplied by the operator workflow.
            # The fixed V1 protocol carries no provenance or original generation time.
            record = ProvenanceRecord.create(
                publisher=PUBLISHER, system=GenerativeSystem(**self.profile["system"]),
                media_kind=MediaKind.IMAGE, action=Action.CREATED, created_at=datetime.now(timezone.utc),
            )
            receipt = self.sdk.mark(source, output, record, profile=self.profile, audio_kind="none")
            if output.stat().st_size > wire.MAX_PNG:
                raise ValueError("PNG exceeds the response limit")
            png = output.read_bytes()
            wire.check_receipt(png, receipt, width, height)
            fields = ("sha256", "sdk_version", "registry_recorded", "token")
            summary = json.dumps({k: receipt[k] for k in fields}).encode()
            logging.info("export %dx%d token=%s sha256=%s seconds=%.3f",
                         width, height, receipt["token"], receipt["sha256"], time.monotonic() - started)
            return png, summary


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        conn = self.request
        try:
            conn.settimeout(10)
            width, height, pixels = wire.receive_frame(conn)
            png, summary = self.server.exporter.mark(pixels, width, height)
            conn.sendall(wire.RESPONSE.pack(b"PNG1", len(summary), len(png)))
            conn.sendall(summary)
            conn.sendall(png)
        except Exception:
            logging.exception("Export request failed")
            try:
                conn.sendall(wire.RESPONSE.pack(b"FAIL", 0, 0))
            except OSError:
                pass


class LocalServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    def __init__(self, path, exporter):
        self.slots = BoundedSemaphore(2)
        self.exporter = exporter
        super().__init__(str(path), Handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            try:
                # Clients request admission before sending their pixels.
                request.settimeout(.2)
                tag, _, _ = wire.REQUEST.unpack(wire.receive(request, wire.REQUEST.size))
                if tag == b"RGB2":
                    request.sendall(wire.ADMISSION.pack(b"BUSY"))
                    logging.info("Export declined: both request slots busy")
            except (OSError, ValueError):
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def remove_stale_socket(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
        raise ValueError("Unexpected file at Ariadne socket path")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as test:
        test.settimeout(1)
        try:
            test.connect(str(path))
        except ConnectionRefusedError:
            path.unlink()
        else:
            raise RuntimeError("An Ariadne service is already listening on this socket")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    os.umask(0o077)
    if os.getuid() == 0:
        raise ValueError("Run as the non-root ComfyUI user")
    info = STATE.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError("Mount a state directory owned by the ComfyUI user with mode 0700")
    kit.require_expected_runtime()
    path = wire.endpoint()
    root = STATE / "kit"
    with exclusive(path.parent / ".listener.lock"), exclusive(STATE / ".kit.lock"):
        remove_stale_socket(path)
        config, profile, identity = development_kit(root)
        started = time.monotonic()
        marker = Watermarker(threads=config["threads"])
        with SDK(marker=marker, identity=identity, registry=Registry(root / "registry/assets.sqlite3"),
                 trust_anchors=root / "config/issuer-roots.pem",
                 verification_scope=config["verification_scope"]) as sdk:
            sdk.check_runtime()
            logging.info("watermark model loaded seconds=%.3f", time.monotonic() - started)
            with LocalServer(path, Exporter(sdk, profile)) as server:
                try:
                    path.chmod(0o600)
                    logging.info("Ariadne Local ready (DEVELOPMENT signing only)")
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
                finally:
                    path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
