"""The dictionary download: a zip with dictionary.md and words.csv that Python's zipfile can read."""
import io, json, subprocess, time, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
proc = subprocess.Popen([str(ROOT / "core/target/release/histsim-server.exe"), str(ROOT / "scenarios/poc.toml"), str(ROOT), "0"], stdout=subprocess.PIPE, text=True)
try:
    base = proc.stdout.readline().strip(); host = base.removeprefix("http://")
    get = lambda p: urllib.request.urlopen(urllib.request.Request(base + p, headers={"Host": host}), timeout=120)
    req = urllib.request.Request(base + "/api/history/control", json.dumps({"action": "step", "years": 150}).encode(), {"Content-Type": "application/json", "Origin": base})
    urllib.request.urlopen(req)
    while True:
        s = json.loads(get("/api/history/status").read())
        if s["year"] >= 150 and not s["playing"]: break
        time.sleep(0.3)
    r = get("/api/history/dictionary?id=0")
    print(r.headers["Content-Disposition"])
    z = zipfile.ZipFile(io.BytesIO(r.read())); print(z.testzip(), z.namelist())
    md = z.read("dictionary.md").decode("utf-8"); print(md[:1500]); print("...", len(md), "chars,", md.count("\n"), "lines")
    csv = z.read("words.csv").decode("utf-8-sig").splitlines(); print(len(csv), csv[:4])
finally:
    proc.kill(); proc.wait()
