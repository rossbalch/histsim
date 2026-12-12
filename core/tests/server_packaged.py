"""The packaged Rust engine (tools/package_engine.py --rust) starts alone and answers: python core/tests/server_packaged.py <engine folder>"""
import json, os, subprocess, sys, tempfile, urllib.request
from pathlib import Path

engine = Path(sys.argv[1]).resolve()
home = tempfile.mkdtemp(prefix="histsim-packaged-")
env = {**os.environ, "HISTSIM_HOME": home}
proc = subprocess.Popen([str(engine / "histsim-server.exe"), "--app", str(engine / "histsim"), "0"], stdout=subprocess.PIPE, text=True, env=env)
try:
    base = proc.stdout.readline().strip(); host = base.removeprefix("http://")
    get = lambda p: urllib.request.urlopen(urllib.request.Request(base + p, headers={"Host": host}), timeout=60).read()
    print("start page:", b"<html" in get("/").lower() or b"<!doctype" in get("/").lower())
    print("presets:", len(json.loads(get("/api/app/presets"))))
    print("schema sections:", len(json.loads(get("/api/app/schema"))))
    print("worlds:", json.loads(get("/api/app/worlds")))
finally:
    proc.kill(); proc.wait()
