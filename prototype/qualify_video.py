"""Qualify the exact client ZIP, operator launcher and an intact generated MP4."""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zipfile import ZipFile

root = Path.cwd()
comfy = root / "ComfyUI"
logs = root / "evidence" / time.strftime("%Y%m%d-%H%M%S", time.gmtime())
logs.mkdir(parents=True)
client_path = comfy / "custom_nodes/ariadne-local-video"
archive = root / "pack/node.zip"
assert not client_path.exists()
with ZipFile(archive) as z:
    assert z.testzip() is None
    z.extractall(client_path)
    assert len(z.namelist()) == 9
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
           ARIADNE_LOCAL_STATE_DIR=str(root/"video-qualification-state"),
           ARIADNE_VIDEO_RUNTIME_DIR=str(root/"video-qualification-runtime"))
socket = Path.home()/".ariadne-comfy-local/export.sock"
assert not socket.exists()
url = "http://127.0.0.1:8198"
image = "ariadne-comfy-local:video-0.1.0"
verifier = "sha256:e93c944a7588542fd40b1a977bc1a959f6621b37780a2779def3ee8abeb1aa10"
workflow = json.loads((client_path/"video-case-api.json").read_text())
ui = json.loads((client_path/"video-case.json").read_text())
for node in ui["nodes"]:
    spec = workflow[str(node["id"])]
    assert node["type"] == spec["class_type"]
    for port in node["inputs"]:
        if port["link"] is None:
            continue
        link, = [r for r in ui["links"] if r[0] == port["link"]]
        assert spec["inputs"][port["name"]] == [str(link[1]), link[2]]


def save(name, data):
    (logs / (name+".json")).write_text(json.dumps(data, indent=2)+"\n")


@contextmanager
def launch(name, command, cwd):
    with (logs / (name+".log")).open("w") as log:
        p = subprocess.Popen(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            yield p
        finally:
            if p.poll() is None:
                p.send_signal(signal.SIGTERM if name != "comfy" else signal.SIGINT)
                try:
                    p.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()


def api(route, value=None):
    with urlopen(Request(url+route, data=json.dumps(value).encode() if value is not None else None,
                         headers={"Content-Type":"application/json"}), timeout=20) as r:
        return r.read()


def run(name, graph, expected, node_id="4"):
    started = time.monotonic()
    post = json.loads(api("/prompt", {"prompt":graph}))
    pid = post["prompt_id"]
    for _ in range(320):
        h = json.loads(api("/history/"+pid))
        if pid in h:
            break
        time.sleep(.5)
    result = h[pid]
    save(name+"-history", result)
    status = result["status"]["status_str"]
    assert status == ("success" if expected else "error"), result["status"]
    if not expected:
        assert not result.get("outputs",{}).get(node_id, {}).get("images")
        assert "local service is running" in json.dumps(result["status"])
        return {"case":name,"status":"expected_error"}
    preview, = result["outputs"][node_id]["images"]
    src = comfy/"output"/preview["subfolder"]/preview["filename"]
    data = api("/view?"+urlencode(preview))
    assert data == src.read_bytes()
    receipt = json.loads(src.with_name(src.name+".receipt.json").read_text())
    sha = hashlib.sha256(data).hexdigest()
    assert sha == receipt["sha256"] and receipt["registry_recorded"] and receipt["sdk_version"]=="0.7.3b2"
    output = logs / (name+src.suffix)
    output.write_bytes(data)
    save(name+"-receipt",receipt)
    print(name, sha, receipt["token"], flush=True)
    return {"case":name,"format":src.suffix,"sha256":sha,"token":receipt["token"],
            "queue_s":round(time.monotonic()-started,3)}


args = [sys.executable,"-u","main.py","--cpu","--listen","127.0.0.1","--port","8198",
        "--disable-all-custom-nodes","--whitelist-custom-nodes",client_path.name,
        "--offline","--disable-auto-launch","--disable-metadata"]
cases = []
with launch("comfy",args,comfy) as p:
    for _ in range(180):
        assert p.poll() is None, "ComfyUI exited"
        try:
            nodes = json.loads(api("/object_info")); break
        except OSError:
            time.sleep(1)
    else:
        raise TimeoutError("ComfyUI not ready")
    assert {"AriadneLocalPNG","AriadneLocalVideo"} <= nodes.keys()
    cases.append(run("offline", workflow, False))
    cmd = ["sh",str(root/"src/prototype/run-video-local.sh"),image]
    start = time.monotonic()
    with launch("service",cmd,root) as service:
        for _ in range(1200):
            assert service.poll() is None, "Ariadne Local Video exited"
            if socket.is_socket() and socket.stat().st_mode & 0o777 == 0o600:
                break
            time.sleep(.1)
        else:
            raise TimeoutError("The launcher did not start the service")
        ready_seconds=round(time.monotonic()-start,3)
        first = run("signed-video", workflow, True)
        cases.append(first)
        png = {"1":{"class_type":"LoadImage","inputs":{"image":"ariadne-unmarked.png"}},
               "2":{"class_type":"AriadneLocalPNG","inputs":{"image":["1",0]}}}
        cases.append(run("signed-png", png, True, "2"))
        service.send_signal(signal.SIGTERM)
        assert service.wait(timeout=35) == 0
assert not socket.exists()
docker = ["docker","run","--rm","--pull","never","--network","none",
          "--user",f"{os.getuid()}:{os.getgid()}","--read-only","--tmpfs","/tmp:rw,nosuid,size=512m"]
for case in cases[1:]:
    path = logs / (case["case"]+case["format"])
    result = subprocess.run(docker+["-v",f"{path}:/data/input{case['format']}:ro",
        verifier,"verify",f"/data/input{case['format']}","--verification-scope","current"],capture_output=True,
        timeout=120)
    (logs/(case["case"]+"-verify.log")).write_bytes(result.stderr)
    r = json.loads(result.stdout)
    save(case["case"]+"-verify",r)
    assert r["watermark"]["token"] == case["token"]
    c = r["c2pa"]
    assert c["signature"] == c["asset_binding"] == "valid" and c["issuer_trust"] == "untrusted"
save("result",{"status":"passed","cases":cases,"initial_start_seconds":ready_seconds,
    "registry_package_sha256":hashlib.sha256(archive.read_bytes()).hexdigest(),
    "comfy_commit":(root/"commit.txt").read_text().strip()})
print("MP4 and PNG separately verified",logs,flush=True)
