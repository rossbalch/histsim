"""A real planet preview through the Rust server (runs the Orogen exporter with Node; about a minute)."""
import json, os, shutil, subprocess, tempfile, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
exe = ROOT / "core/target/release/histsim-server.exe"
home = Path(tempfile.mkdtemp(prefix="histsim-prev-"))
proc = subprocess.Popen([str(exe), "--app", str(ROOT), "0"], stdout=subprocess.PIPE, text=True, env={**os.environ, "HISTSIM_HOME": str(home)})
try:
    base = proc.stdout.readline().strip(); host = base.removeprefix("http://")
    get = lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(base + p, headers={"Host": host}), timeout=60).read())
    def post(p, b):
        return json.loads(urllib.request.urlopen(urllib.request.Request(base + p, json.dumps(b).encode(), {"Content-Type": "application/json", "Origin": base}), timeout=60).read())
    pre = get("/api/app/presets")
    job = post("/api/app/preview", {"build": pre["planets"][0]["build"]})
    print("started:", job)
    t = time.time()
    while time.time() - t < 240:
        job = get(f"/api/app/preview?id={job['id']}")
        if job["state"] != "running":
            break
        time.sleep(2)
    print("preview:", job)
    if job["state"] == "done":
        img = urllib.request.urlopen(urllib.request.Request(base + job["image"], headers={"Host": host})).read()
        print("image:", len(img), img[:4])
        again = post("/api/app/preview", {"build": pre["planets"][0]["build"]})
        print("again (cached):", again["state"], again["facts"])
finally:
    proc.kill(); proc.wait(); shutil.rmtree(home, ignore_errors=True)
