"""Install a pinned upstream PyAV wheel in an operator-owned directory."""
import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import stat
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

WHEEL_URL = ("https://files.pythonhosted.org/packages/e1/7f/"
             "9f1237feb894afa472ef834aa1fbfe4d6398f28dc7e86a1b418650204c36/"
             "av-19.0.2-cp312-abi3-manylinux_2_28_x86_64.whl")
WHEEL_HASH = "9c1da7aad0fa6c13b4a5c1e7985be0d13f8526a96284573acaf3d55ead6d3fe8"
WHEEL_BYTES = 34_990_159
TOP = {"av", "av.libs", "av-19.0.2.dist-info"}


def install(root, check=False):
    if not root.is_dir() or root.stat().st_uid != os.getuid() or stat.S_IMODE(root.stat().st_mode) != 0o700:
        raise ValueError("Use a private video runtime directory (0700) owned by your user")
    final = root / WHEEL_HASH
    if final.is_dir() and (final / ".complete").is_file():
        if (final / ".complete").read_text().strip() != WHEEL_HASH or not all((final / d).is_dir() for d in TOP):
            raise ValueError("The installed video runtime is incomplete")
        return True
    if check:
        return False
    with (root / ".install.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if install(root, check=True):
            return True
        if final.exists():
            raise ValueError("Move aside the incomplete video runtime directory before retrying")
        with tempfile.TemporaryDirectory(dir=root, prefix=".download-") as work:
            wheel = Path(work) / "source.whl"
            content = Path(work) / "runtime"
            content.mkdir()
            h = hashlib.sha256()
            with urlopen(WHEEL_URL, timeout=30) as response, wheel.open("wb") as output:
                remaining = WHEEL_BYTES
                for block in iter(lambda: response.read(1024 * 1024), b""):
                    remaining -= len(block)
                    if remaining < 0:
                        raise ValueError("Video dependency exceeded the expected size")
                    h.update(block)
                    output.write(block)
            if remaining or h.hexdigest() != WHEEL_HASH:
                raise ValueError("Video dependency did not match the pinned size and SHA-256")
            with ZipFile(wheel) as z:
                if sum(i.file_size for i in z.infolist()) > 160 * 1024**2:
                    raise ValueError("Video dependency exceeds the extracted size limit")
                for member in z.infolist():
                    name = Path(member.filename)
                    if (not name.parts or name.is_absolute() or ".." in name.parts
                            or name.parts[0] not in TOP or stat.S_ISLNK(member.external_attr >> 16)):
                        raise ValueError("Unexpected file in PyAV wheel")
                    if member.is_dir():
                        continue
                    path = content / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(member) as source, path.open("xb") as target:
                        shutil.copyfileobj(source, target)
            assert all((content / d).is_dir() for d in TOP)
            (content / ".complete").write_text(WHEEL_HASH + "\n")
            content.rename(final)
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    os.umask(0o077)
    raise SystemExit(0 if install(args.directory, check=args.check) else 1)


if __name__ == "__main__":
    main()
