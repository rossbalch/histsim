"""Sea lanes drawn over the ocean cells: play a history and read the network view's lanes."""
import json, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
exe = ROOT / "core/target/release/histsim-server.exe"
years = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
proc = subprocess.Popen([str(exe), str(ROOT / "scenarios" / (sys.argv[2] if len(sys.argv) > 2 else "poc.toml")), str(ROOT), "0"], stdout=subprocess.PIPE, text=True)
try:
    base = proc.stdout.readline().strip(); host = base.removeprefix("http://")
    get = lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(base + p, headers={"Host": host}), timeout=300).read())
    urllib.request.urlopen(urllib.request.Request(base + "/api/history/control", json.dumps({"action": "step", "years": years}).encode(), {"Content-Type": "application/json", "Origin": base}), timeout=300).read()
    for _ in range(3000):
        s = get("/api/history/status")
        if not s["playing"] and not s["starting"] and s["year"] == years:
            break
        time.sleep(0.2)
    t0 = time.time()
    net = get(f"/api/history/network?year={years}")
    print("network in %.2fs" % (time.time() - t0), "routes", len(net["routes"]))
    lanes = [r for r in net["routes"] if r["lane"]]
    print("lanes", len(lanes), "points per lane", [len(r["path"]) for r in lanes][:20])
    if lanes:
        print("first lane", lanes[0]["path"][:6])
finally:
    proc.kill(); proc.wait()
