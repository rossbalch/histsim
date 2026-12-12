"""Branches and going back in the Rust server: a forced event in a past year, a plain fork, a rewind, switch and drop."""
import json, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
exe = ROOT / "core/target/release/histsim-server.exe"
proc = subprocess.Popen([str(exe), str(ROOT / "scenarios/poc.toml"), str(ROOT), "0"], stdout=subprocess.PIPE, text=True)
try:
    base = proc.stdout.readline().strip(); host = base.removeprefix("http://")
    get = lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(base + p, headers={"Host": host}), timeout=120).read())
    def post(p, b):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(base + p, json.dumps(b).encode(), {"Content-Type": "application/json", "Origin": base}), timeout=120).read())
        except urllib.error.HTTPError as e:
            return {"HTTP": e.code, "error": json.loads(e.read())["error"]}
    ctl = lambda b: post("/api/history/control", b)
    def settle(year=None, tries=900):
        for _ in range(tries):
            s = get("/api/history/status")
            if not s["playing"] and not s["branching"] and not s["starting"] and (year is None or s["year"] == year):
                return s
            time.sleep(0.2)
        raise SystemExit(f"never settled: {s['year']} {s['playing']} {s['branching']}")
    show = lambda tag, s: print(tag, s["year"], "branch", s["branch"], [(b["id"], b["name"], b["parent"], b["forked"], b["year"]) for b in s["branches"]], "events", s["events"], "err", s["error"])
    ctl({"action": "step", "years": 60}); s = settle(60); show("played", s)
    print("trigger past:", ctl({"action": "trigger", "year": 30, "event": {"type": "earthquake", "size": 4}})["branch"])
    s = settle(60); show("after event branch", s)
    evs = get("/api/history/events"); print("events in 30:", [(e["year"], e["type"]) for e in evs if e["year"] == 30])
    cmp = get("/api/history/compare?other=0")
    print("compare:", {k: (v if not isinstance(v, (list, dict)) or k in ("people", "languages") else len(v)) for k, v in cmp.items()})
    import struct
    d = urllib.request.urlopen(urllib.request.Request(base + "/api/history/layer?key=difference&other=0", headers={"Host": host})).read()
    vals = [v for v in struct.unpack(f"<{len(d)//4}f", d) if v == v]
    print("difference layer:", len(vals), min(vals, default=None), max(vals, default=None))
    ctl({"action": "branch", "year": 40}); s = settle(40); show("plain branch", s)
    ctl({"action": "rewind", "year": 25}); s = settle(25); show("rewound", s)
    print("frames:", s["frames"])
    ctl({"action": "switch", "branch": 0}); s = settle(60); show("switched to 0", s)
    print("switch bad:", ctl({"action": "switch", "branch": 9}))
    ctl({"action": "drop", "branch": 1}); s = settle(60); show("dropped 1", s)
    print("drop last:", ctl({"action": "drop", "branch": 0}) if len(s["branches"]) < 2 else "more")
    ctl({"action": "step", "years": 5}); s = settle(65); show("carried on", s)
    print("reset, no fantasy:", ctl({"action": "reset", "fantasy": "none", "seed": 3}).get("fantasy"))
    s = get("/api/history/status"); print("species now:", s["species"], s["fantasy"], "seed", s["seed"])
    ctl({"action": "step", "years": 5}); s = settle(5); show("replayed", s)
    print("species after:", s["species"])
    print("bad fantasy:", ctl({"action": "reset", "fantasy": "lots"}))
finally:
    proc.kill(); proc.wait()
