"""Region export from the Rust server: play a history, export a circle and list what the zip holds."""
import io, json, subprocess, sys, time, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
exe = ROOT / "core/target/release/histsim-server.exe"
years = int(sys.argv[1]) if len(sys.argv) > 1 else 1200
lat, lon, radius = (float(x) for x in (sys.argv[2:5] if len(sys.argv) > 4 else (-50, 70, 800)))
proc = subprocess.Popen([str(exe), str(ROOT / "scenarios/poc.toml"), str(ROOT), "0"], stdout=subprocess.PIPE, text=True)
try:
    base = proc.stdout.readline().strip(); host = base.removeprefix("http://")
    get = lambda p: urllib.request.urlopen(urllib.request.Request(base + p, headers={"Host": host}), timeout=300).read()
    urllib.request.urlopen(urllib.request.Request(base + "/api/history/control", json.dumps({"action": "step", "years": years}).encode(), {"Content-Type": "application/json", "Origin": base}), timeout=300).read()
    for _ in range(3000):
        s = json.loads(get("/api/history/status"))
        if not s["playing"] and not s["starting"] and s["year"] == years:
            break
        time.sleep(0.2)
    z = zipfile.ZipFile(io.BytesIO(get(f"/api/history/export?lat={lat}&lon={lon}&radius={radius}")))
    for i in z.infolist():
        print(i.filename, i.file_size)
    out = Path(sys.argv[5]) if len(sys.argv) > 5 else None
    if out:
        z.extractall(out)
    data = json.loads(z.read("region/region.json"))
    print(data["title"], "|", len(data["towns"]), "towns,", len(data["ruins"]), "ruins,", len(data["realms"]), "realms,", len(data["timeline"]), "events")
finally:
    proc.kill(); proc.wait()
