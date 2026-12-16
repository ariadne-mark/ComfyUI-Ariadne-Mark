"""Local protocol. A request is one fixed RGB frame, never a path or command."""
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import struct

SDK = "0.7.3b2"
REQUEST = struct.Struct("!4sHH")
VIDEO_REQUEST = struct.Struct("!4sI")
ADMISSION = struct.Struct("!4s")
RESPONSE = struct.Struct("!4sII")
MAX_RECEIPT = 16384
MAX_PNG = 64 * 1024**2
MAX_VIDEO_INPUT = 64 * 1024**2
MAX_VIDEO_OUTPUT = 128 * 1024**2
PNG = b"\x89PNG\r\n\x1a\n"


def endpoint(create=False):
    base = Path.home() / ".ariadne-comfy-local"
    if create:
        base.mkdir(mode=0o700, exist_ok=True)
    meta = base.lstat()
    if (not stat.S_ISDIR(meta.st_mode) or meta.st_uid != os.getuid()
            or stat.S_IMODE(meta.st_mode) != 0o700):
        raise PermissionError("Ariadne socket directory must be private (0700) and owned by you")
    return base / "export.sock"


def size(width, height):
    if not (256 <= width <= 4096 and 256 <= height <= 4096):
        raise ValueError("Each side must be 256–4096 pixels")
    return width * height * 3


def receive(conn, length):
    data = bytearray()
    while len(data) < length:
        block = conn.recv(min(length - len(data), 65536))
        if not block:
            raise ValueError("Incomplete Ariadne message")
        data.extend(block)
    return bytes(data)


def receive_frame(conn, header=None):
    if header is None:
        header = receive(conn, REQUEST.size)
    tag, width, height = REQUEST.unpack(header)
    if tag not in (b"RGB1", b"RGB2"):
        raise ValueError("Unknown request")
    length = size(width, height)
    if tag == b"RGB2":
        conn.sendall(ADMISSION.pack(b"RDY1"))
    pixels = receive(conn, length)
    if conn.recv(1):
        raise ValueError("Unexpected request data")
    return width, height, pixels


def check_result(data, receipt):
    if (not isinstance(receipt, dict) or receipt.get("sdk_version") != SDK
            or receipt.get("registry_recorded") is not True
            or not isinstance(receipt.get("token"), str)
            or not re.fullmatch("[0-9a-f]{16}", receipt["token"])
            or receipt.get("sha256") != hashlib.sha256(data).hexdigest()):
        raise ValueError("Ariadne output and receipt do not match")


def check_mp4(data):
    if len(data) < 16 or data[4:8] != b"ftyp":
        raise ValueError("Expected an MP4 with an ftyp box")


def check_receipt(png, receipt, width, height):
    if (not png.startswith(PNG) or png[12:16] != b"IHDR"
            or png[16:24] != struct.pack("!II", width, height)):
        raise ValueError("Ariadne output dimensions do not match")
    check_result(png, receipt)


def export_rgb(width, height, pixels):
    if len(pixels) != size(width, height):
        raise ValueError("Expected one RGB frame")
    png, receipt = _export(REQUEST.pack(b"RGB2", width, height), pixels, b"PNG1", MAX_PNG)
    check_receipt(png, receipt, width, height)
    return png, receipt


def export_mp4(video):
    if len(video) > MAX_VIDEO_INPUT:
        raise ValueError("Input MP4 exceeds 64 MiB")
    check_mp4(video)
    mp4, receipt = _export(VIDEO_REQUEST.pack(b"VID2", len(video)), video, b"MP41", MAX_VIDEO_OUTPUT)
    check_mp4(mp4)
    check_result(mp4, receipt)
    return mp4, receipt


def _export(header, media, expected, maximum):
    try:
        path = endpoint()
        meta = path.lstat()
        if (not stat.S_ISSOCK(meta.st_mode) or meta.st_uid != os.getuid()
                or stat.S_IMODE(meta.st_mode) != 0o600):
            raise ValueError("Unsafe Ariadne socket")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(5)
            conn.connect(str(path))
            conn.sendall(header)
            admission, = ADMISSION.unpack(receive(conn, ADMISSION.size))
            if admission == b"BUSY":
                raise RuntimeError("Ariadne local service is busy. Retry after the current exports finish.")
            if admission == b"UNAV":
                raise RuntimeError("Start the Ariadne Local Video service to export MP4.")
            if admission != b"RDY1":
                raise RuntimeError("Ariadne local service rejected the request. Check the client and service versions.")
            conn.sendall(media)
            conn.shutdown(socket.SHUT_WR)
            conn.settimeout(180)
            status, nr, npng = RESPONSE.unpack(receive(conn, RESPONSE.size))
            if status != expected:
                raise RuntimeError("Ariadne export failed. Check the local service log.")
            if not (0 < nr <= MAX_RECEIPT and 0 < npng <= maximum):
                raise ValueError("Invalid Ariadne response length")
            receipt = json.loads(receive(conn, nr))
            if not isinstance(receipt, dict) or set(receipt) != {"sha256", "sdk_version", "registry_recorded", "token"}:
                raise ValueError("Invalid Ariadne receipt fields")
            png = receive(conn, npng)
    except (FileNotFoundError, ConnectionRefusedError) as exc:
        raise RuntimeError("Check that the Ariadne local service is running under your account.") from exc
    except PermissionError as exc:
        raise RuntimeError("Ariadne local service access denied. Check the socket ownership and permissions.") from exc
    except TimeoutError as exc:
        raise RuntimeError("Ariadne local service timed out. Check the service log.") from exc
    except OSError as exc:
        raise RuntimeError("Ariadne local service connection failed. Check the service log.") from exc
    return png, receipt
