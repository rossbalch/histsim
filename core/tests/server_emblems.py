"""Realm emblems from the Rust server: play a history and read each realm's arms, blazon and story."""
import json, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
exe = ROOT / "core/target/release/histsim-server.exe"
years = int(sys.argv[1]) if len(sys.argv) > 1 else 900
proc = subprocess.Popen([str(exe), str(ROOT / "scenarios/poc.toml"), str(ROOT), "0"], stdout=subprocess.PIPE, text=True)
try:
    base = proc.stdout.readline().strip(); host = base.removeprefix("http://")
    get = lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(base + p, headers={"Host": host}), timeout=300).read())
    urllib.request.urlopen(urllib.request.Request(base + "/api/history/control", json.dumps({"action": "step", "years": years}).encode(), {"Content-Type": "application/json", "Origin": base}), timeout=300).read()
    for _ in range(3000):
        s = get("/api/history/status")
        if not s["playing"] and not s["starting"] and s["year"] == years:
            break
        time.sleep(0.2)
    realms = get("/api/history/realms")
    print("year", s["year"], "realms", len(realms))
    shown = 0
    for r in realms[:12]:
        full = get(f"/api/history/realm?id={r['id']}")
        e = full.get("emblem")
        if not e:
            print(r["id"], r["name"], "no emblem"); continue
        print(r["id"], r["name"], "|", e["blazon"], "|", len(e["svg"]), "bytes,", len(e["story"]), "versions")
        if shown == 0:
            Path(__file__).resolve().parent.joinpath("emblem_sample.svg").write_text(e["svg"], encoding="utf-8")
            print("  story:", e["story"][0]["text"])
        shown += 1
finally:
    proc.kill(); proc.wait()
