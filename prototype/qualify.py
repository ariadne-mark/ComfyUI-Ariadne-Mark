"""Linux development fixture only. Run from a fresh lab directory (see README)."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import time
from urllib.parse import urlencode
from urllib.request import urlopen, Request

resident = "--resident" in sys.argv
root = Path.cwd()
comfy = root / "ComfyUI"
source = Path(__file__).resolve().parent
logs = root / "evidence" / time.strftime("%Y%m%d-%H%M%S", time.gmtime())
logs.mkdir(parents=True)
print(logs, flush=True)
config = root / "private/adapter.local.json"
image = ((root / "verifier-image.id").read_text().strip() if resident
         else json.loads(config.read_text())["runner"]["image"])
resident_image = (root / "resident-image.id").read_text().strip() if resident else None
base = "http://127.0.0.1:8196"
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
env.pop("ARIADNE_COMFY_CONFIG", None)
env.pop("ARIADNE_LOCAL_STATE_DIR", None)
env["HOME"] = str(root / "run-home")
Path(env["HOME"]).mkdir(mode=0o700, exist_ok=True)
endpoint = Path(env["HOME"]) / ".ariadne-comfy-local/export.sock"
workflow = json.loads((source / "image-api.json").read_text())
cases = []


def save(name, value):
    (logs / (name + ".json")).write_text(json.dumps(value, indent=2) + "\n")


@contextmanager
def process(name, cwd, args, extra=None, interpreter=sys.executable):
    with (logs / (name + ".log")).open("w") as f:
        p = subprocess.Popen([interpreter, *args], cwd=cwd,
                             env={**env, **(extra or {})}, stdout=f, stderr=subprocess.STDOUT)
        try:
            yield p
        finally:
            if p.poll() is None:
                p.send_signal(signal.SIGINT)
                try:
                    p.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()


def request(path, data=None):
    req = Request(base + path, data=None if data is None else json.dumps(data).encode(),
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=15) as resp:
        return json.load(resp)


def run(label, expect):
    before = set((comfy / "output").glob("ariadne_*"))
    graph = dict(workflow)
    if not expect:
        del graph["3"]
    start = time.monotonic()
    submitted = request("/prompt", {"prompt": graph})
    save(label + "-submission", submitted)
    pid = submitted["prompt_id"]
    for _ in range(420):
        h = request("/history/" + pid)
        if pid in h:
            break
        time.sleep(.5)
    history = h[pid]
    save(label + "-history", history)
    status = history["status"]["status_str"]
    new = set((comfy / "output").glob("ariadne_*")) - before
    assert status == ("success" if expect else "error"), status
    assert len(new) == int(expect)
    case = dict(case=label, status=status, seconds=round(time.monotonic() - start, 3))
    if expect:
        for key, name in [("2", "signed"), ("3", "original")]:
            item, = history["outputs"][key]["images"]
            file = comfy / "output" / item["subfolder"] / item["filename"]
            with urlopen(base + "/view?" + urlencode(item), timeout=15) as resp:
                data = resp.read()
            assert data == file.read_bytes()
            (logs / f"{label}-{name}.png").write_bytes(data)
            case[name] = hashlib.sha256(data).hexdigest()
            if key == "2":
                assert file.parent in new
                receipt = json.loads(file.with_suffix(".png.receipt.json").read_text())
                assert set(receipt) == {"sha256", "token", "registry_recorded", "sdk_version"}
                assert receipt["sha256"] == case[name] and receipt["sdk_version"] == "0.7.3b2"
                assert receipt["registry_recorded"] is True
                save(label + "-receipt", receipt)
                case["id"] = receipt["token"]
        assert case["original"] != case["signed"]
    else:
        assert not history.get("outputs", {}).get("2", {}).get("images")
        assert "Ariadne local service" in json.dumps(history["status"])
    cases.append(case)
    print(case, flush=True)
    save("cases", cases)


def verify(name, token):
    # The verifier receives just one PNG, no registry, receipt or expected ID.
    args = ["docker", "run", "--rm", "--pull", "never", "--network", "none",
            "--cpus", "2", "--memory", "4g", "--user", f"{os.getuid()}:{os.getgid()}",
            "--read-only", "--tmpfs", "/tmp:rw,nosuid,size=512m",
            "-v", str(logs / (name + ".png")) + ":/data/input.png:ro",
            image, "verify", "/data/input.png", "--verification-scope", "current"]
    p = subprocess.run(args, capture_output=True, timeout=120)
    (logs / (name + "-verify.log")).write_bytes(p.stderr)
    (logs / (name + "-verify.json")).write_bytes(p.stdout)
    report = json.loads(p.stdout)
    c = report["c2pa"]
    assert report["watermark"].get("token") == token, report
    if token:
        assert c["signature"] == c["asset_binding"] == "valid"
        assert c["issuer_trust"] == "untrusted"
    else:
        assert c.get("signature") != "valid" and c.get("asset_binding") != "valid"
    print("Independent verification", name, c.get("signature"), token, flush=True)


args = ["main.py", "--cpu", "--listen", "127.0.0.1", "--port", "8196",
        "--disable-all-custom-nodes", "--whitelist-custom-nodes", "ariadne_local",
        "--offline", "--disable-auto-launch", "--disable-metadata"]
assert not endpoint.exists()
with process("comfy", comfy, ["-u", *args]) as proc:
    for _ in range(180):
        assert proc.poll() is None, "ComfyUI exited"
        try:
            info = request("/object_info")
            break
        except OSError:
            time.sleep(1)
    else:
        raise TimeoutError("ComfyUI failed to start")
    nodes = {k: v for k, v in info.items() if k.startswith("Ariadne")}
    save("nodes", nodes)
    assert set(nodes) == {"AriadneLocalPNG"}
    assert set(nodes["AriadneLocalPNG"]["input"]["required"]) == {"image"}
    assert b"ARIADNE_COMFY_CONFIG=" not in Path(f"/proc/{proc.pid}/environ").read_bytes()
    run("offline", False)
    if resident:
        launch = [str(source / "run-local.sh"), resident_image]
        started = time.monotonic()
        with process("resident", source, launch, interpreter="/bin/sh") as server:
            for _ in range(500):
                assert server.poll() is None, "Container exited"
                if endpoint.is_socket() and endpoint.stat().st_mode & 0o777 == 0o600:
                    break
                time.sleep(.1)
            else:
                raise TimeoutError("Container did not become ready")
            ready_s = round(time.monotonic() - started, 3)
            assert endpoint.stat().st_uid == os.getuid()
            assert endpoint.parent.stat().st_mode & 0o777 == 0o700
            run("first", True)
            run("repeat", True)
            server.terminate()
            assert server.wait(timeout=35) == 0
        assert not endpoint.exists()
        run("stopped", False)
        service_log = (logs / "resident.log").read_text()
        assert service_log.count("watermark model loaded") == 1
        assert service_log.count("export 512x320") == 2
        assert cases[1]["id"] != cases[2]["id"]
        assert cases[1]["original"] == cases[2]["original"]
        kit = Path(env["HOME"]) / ".local/share/ariadne-comfy-local/kit"
        with sqlite3.connect(f"file:{kit / 'registry/assets.sqlite3'}?mode=ro", uri=True) as db:
            for case in cases[1:3]:
                sha256, receipt = db.execute("SELECT sha256, receipt FROM assets WHERE token=?",
                                             (case["id"],)).fetchone()
                assert sha256 == case["signed"]
                full = json.loads(receipt)
                assert full["development_identity"] and full["asset_id"] and full["verification"]
        keys = list((kit / "private/provider").glob("*.key")) + list((kit / "private/provider").glob("*key.pem"))
        assert keys and all(p.stat().st_mode & 0o077 == 0 for p in keys)
    else:
        for label in ("first", "repeat"):
            with process("service-" + label, source.parent, ["-u", "-m", "prototype.service",
                         "--comfy-root", str(comfy)], {"ARIADNE_COMFY_CONFIG": str(config)}) as server:
                for _ in range(100):
                    assert server.poll() is None, "Service exited"
                    if endpoint.is_socket():
                        break
                    time.sleep(.1)
                assert endpoint.stat().st_mode & 0o777 == 0o600
                run(label, True)
                if label == "repeat":
                    server.terminate()
                    assert server.wait(timeout=10) == 0
            assert not endpoint.exists()
            if label == "first":
                run("stopped", False)
        assert cases[1]["id"] != cases[3]["id"]
        assert cases[1]["original"] == cases[3]["original"]
verify("first-original", None)
verify("first-signed", cases[1]["id"])
verify("repeat-signed", cases[2 if resident else 3]["id"])
save("result", dict(status="passed", cases=cases, sdk_image=image,
                    comfy_commit=(root / "commit.txt").read_text().strip(),
                    verified=2, negative_controls=1, signer="development",
                    container=resident_image, ready_s=ready_s if resident else None))
print("PASS", flush=True)
