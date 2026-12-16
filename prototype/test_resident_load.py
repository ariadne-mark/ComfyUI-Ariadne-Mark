"""Exercise simultaneous requests against a real Linux resident container."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import socket
import sys
import time
from unittest.mock import patch

from PIL import Image

from .ariadne_local import protocol as wire


def open_request(path, width, height, modern):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(15)
        sock.connect(str(path))
        sock.sendall(wire.REQUEST.pack(b"RGB2" if modern else b"RGB1", width, height))
        if modern:
            assert wire.ADMISSION.unpack(wire.receive(sock, wire.ADMISSION.size)) == (b"RDY1",)
        return sock.dup()


def finish(sock, pixels, width, height):
    with sock:
        sock.settimeout(30)
        sock.sendall(pixels)
        sock.shutdown(socket.SHUT_WR)
        status, meta_size, png_size = wire.RESPONSE.unpack(wire.receive(sock, wire.RESPONSE.size))
        assert status == b"PNG1"
        receipt = json.loads(wire.receive(sock, meta_size))
        png = wire.receive(sock, png_size)
        wire.check_receipt(png, receipt, width, height)
        return receipt["token"]


def exercise(path, image, output, modern):
    with Image.open(image) as source:
        width, height = source.size
        pixels = source.convert("RGB").tobytes()
    cases = []
    with patch.object(Path, "home", return_value=path.parent.parent):
        for count in (2, 3):
            with (open_request(path, width, height, modern) as first,
                  open_request(path, width, height, modern) as second,
                  ThreadPoolExecutor(max_workers=2) as pool):
                overload = None
                if count == 3:
                    # Legacy protocol has no accept acknowledgement; let both
                    # receivers reach their body reads before testing overload.
                    if not modern:
                        time.sleep(.25)
                    start = time.monotonic()
                    try:
                        wire.export_rgb(width, height, pixels)
                    except RuntimeError as exc:
                        overload = {"error": str(exc), "seconds": round(time.monotonic() - start, 3)}
                    else:
                        raise AssertionError("The third concurrent request was admitted")
                    if modern:
                        assert "busy" in overload["error"].lower(), overload
                    else:
                        assert "running under your account" in overload["error"], overload
                started = time.monotonic()
                one = pool.submit(finish, first, pixels, width, height)
                two = pool.submit(finish, second, pixels, width, height)
                tokens = [one.result(), two.result()]
                assert len(set(tokens)) == 2
                case = dict(requests=count, successful=tokens, overload=overload,
                            accepted_pair_s=round(time.monotonic() - started, 3))
                cases.append(case)
                print(json.dumps(case), flush=True)
        png, receipt = wire.export_rgb(width, height, pixels)
        output.mkdir(parents=True, exist_ok=True)
        (output / "recovery.png").write_bytes(png)
        (output / "result.json").write_text(json.dumps(
            {"cases": cases, "recovery": receipt["token"], "sha256": receipt["sha256"]}, indent=2) + "\n")
        print("Recovery", receipt["token"], flush=True)


if __name__ == "__main__":
    endpoint_path, fixture, output_path = map(Path, sys.argv[1:4])
    exercise(endpoint_path, fixture, output_path, modern="--rgb2" in sys.argv)
