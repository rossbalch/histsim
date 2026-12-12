"""Town plans from the Rust server: play a history, find lived-in settlements and draw their plans."""
import json, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
exe = ROOT / "core/target/release/histsim-server.exe"
years = int(sys.argv[1]) if len(sys.argv) > 1 else 900
proc = subprocess.Popen([str(exe), str(ROOT / "scenarios/poc.toml"), str(ROOT), "0"], stdout=subprocess.PIPE, text=True)
try:
    base = proc.stdout.readline().strip(); host = base.removeprefix("http://")
    def get(p):
        return json.loads(urllib.request.urlopen(urllib.request.Request(base + p, headers={"Host": host}), timeout=300).read())
    def post(p, b):
        return json.loads(urllib.request.urlopen(urllib.request.Request(base + p, json.dumps(b).encode(), {"Content-Type": "application/json", "Origin": base}), timeout=300).read())
    post("/api/history/control", {"action": "step", "years": years})
    for _ in range(3000):
        s = get("/api/history/status")
        if not s["playing"] and not s["starting"] and s["year"] == years:
            break
        time.sleep(0.2)
    print("year", s["year"], "places", s["places"] if "places" in s else None)
    out = Path(__file__).resolve().parent / "town_out"; out.mkdir(exist_ok=True)
    done = 0
    for i in range(0, 400):
        try:
            t = get(f"/api/history/town?settlement={i}")
        except urllib.error.HTTPError as e:
            continue
        svg = t.pop("svg")
        (out / f"town_{i}.svg").write_text(svg, encoding="utf-8")
        print(i, {k: t[k] for k in ("name", "people", "ground", "building", "language", "capital")}, len(svg), "bytes", svg.count("<path"), "paths")
        done += 1
        if done >= 6:
            break
    print("drawn", done)
finally:
    proc.kill(); proc.wait()
