import hashlib
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from .ariadne_local import protocol as wire
from .service import handle


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = patch.object(Path, "home", return_value=Path(temp.name))
        home.start()
        self.addCleanup(home.stop)
        self.path = wire.endpoint(create=True)

    def test_other_users_must_not_have_access(self):
        self.path.parent.chmod(0o755)
        with self.assertRaises(PermissionError):
            wire.endpoint()

    def test_fake_socket(self):
        self.path.touch()
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            wire.export_rgb(256, 256, bytes(256 * 256 * 3))

    def test_unavailable(self):
        with self.assertRaisesRegex(RuntimeError, "local service"):
            wire.export_rgb(256, 256, bytes(256 * 256 * 3))

    def test_invalid_requests_never_reach_sdk(self):
        header = wire.REQUEST.pack(b"RGB1", 256, 256)
        for raw in [b"/etc", wire.REQUEST.pack(b"XYZ1", 256, 256),
                    wire.REQUEST.pack(b"RGB1", 65535, 256), header + b"cut",
                    header + bytes(256 * 256 * 3) + b"extra"]:
            with self.subTest(length=len(raw)), patch("prototype.service.export_job") as sdk:
                a, b = socket.socketpair()
                with a, b:
                    a.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 512 * 1024)
                    a.settimeout(2)
                    a.sendall(raw)
                    a.shutdown(socket.SHUT_WR)
                    with self.assertRaises(ValueError):
                        handle(b, {})
                sdk.assert_not_called()

    def test_receipt(self):
        png = wire.PNG + bytes(4) + b"IHDR" + bytes.fromhex("0000010000000100")
        receipt = dict(sha256=hashlib.sha256(png).hexdigest(), sdk_version=wire.SDK,
                       registry_recorded=True, token="0123456789abcdef")
        wire.check_receipt(png, receipt, 256, 256)
        for field, value in [("registry_recorded", False), ("token", "xx"), ("token", 1234567890123456),
                             ("sha256", "bad"), ("sdk_version", "old")]:
            with self.assertRaises(ValueError):
                wire.check_receipt(png, {**receipt, field: value}, 256, 256)
        with self.assertRaises(ValueError):
            wire.check_receipt(png + b"tamper", receipt, 256, 256)

    def test_bad_response(self):
        for status, length, expected in [(b"FAIL", 0, RuntimeError),
                                         (b"PNG1", wire.MAX_PNG + 1, ValueError),
                                         (b"PNG1", 16, ValueError)]:
            with self.subTest(n=length), patch.object(wire, "receive") as recv:
                with socket.socket(socket.AF_UNIX) as listener:
                    listener.bind(str(self.path))
                    self.path.chmod(0o600)
                    listener.listen()
                    recv.side_effect = [wire.ADMISSION.pack(b"RDY1"), wire.RESPONSE.pack(status, 2, length), b"{}", b"broken"]
                    with self.assertRaises(expected):
                        wire.export_rgb(256, 256, bytes(256 * 256 * 3))
                self.path.unlink()
