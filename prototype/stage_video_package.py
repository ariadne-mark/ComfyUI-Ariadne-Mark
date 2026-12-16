"""Build a standalone Registry package from the thin client and its docs."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tomllib
from zipfile import ZipFile

here = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument("destination", type=Path)
p.add_argument("--check-archive", action="store_true")
args = p.parse_args()
target = args.destination.resolve()
files = {
    **{f.name: f for f in (here / "ariadne_local").glob("*.py")},
    **{f.name: f for f in (here / "video-package").iterdir()},
    "LICENSE": here.parent / "LICENSE",
    "video-case.json": here / "video-case.json",
    "video-case-api.json": here / "video-case-api.json",
}
assert set(files) == {"__init__.py", "node.py", "protocol.py", "pyproject.toml", "README.md",
                      "LICENSE", "node_list.json", "video-case.json", "video-case-api.json"}
if args.check_archive:
    meta = tomllib.loads((target / "pyproject.toml").read_text())
    assert meta["project"]["name"] == "ariadne-local-video"
    assert meta["project"]["version"] == "0.1.0"
    assert meta["tool"]["comfy"]["PublisherId"] == "ariadne-mark"
    archive = target / "node.zip"
    with ZipFile(archive) as z:
        assert set(z.namelist()) == set(files) and z.testzip() is None
        assert all(z.read(name) == src.read_bytes() for name, src in files.items())
    hashes = {name:hashlib.sha256(src.read_bytes()).hexdigest() for name,src in files.items()}
    qualified = here / "video-qualified.json"
    if qualified.is_file():
        assert hashes == json.loads(qualified.read_text())["files"]
    print(json.dumps({"sha256":hashlib.sha256(archive.read_bytes()).hexdigest(),
                      "files":hashes},indent=2))
else:
    target.mkdir(parents=True)
    for name, path in files.items():
        shutil.copyfile(path, target / name)
    subprocess.run(["git", "init", "-q", str(target)], check=True)
    subprocess.run(["git", "-C", str(target), "add", "--", *files], check=True)
