"""The app routes of the Rust server, in a scratch library: settings, a world made, built (linked from an example),
opened, played, saved and loaded, closed and deleted. Starts its own server and stops it."""
import json, os, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
exe = ROOT / "core/target/release/histsim-server.exe"
home = Path(tempfile.mkdtemp(prefix="histsim-app-"))
env = {**os.environ, "HISTSIM_HOME": str(home)}
proc = subprocess.Popen([str(exe), "--app", str(ROOT), "0"], stdout=subprocess.PIPE, text=True, env=env)
try:
    base = proc.stdout.readline().strip()
    host = base.removeprefix("http://")

    def get(path, raw=False):
        r = urllib.request.Request(base + path, headers={"Host": host})
        with urllib.request.urlopen(r, timeout=120) as x:
            data = x.read()
            return data if raw else json.loads(data)

    def post(path, body):
        r = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json", "Origin": base})
        try:
            with urllib.request.urlopen(r, timeout=120) as x:
                return json.loads(x.read())
        except urllib.error.HTTPError as e:
            return {"HTTP": e.code, "error": json.loads(e.read())["error"]}

    page = get("/", raw=True)
    print("start page:", len(page), b"<title" in page)
    sch, pre = get("/api/app/schema"), get("/api/app/presets")
    print("schema:", list(sch), len(sch["sections"]), "presets:", [p["id"] for p in pre["planets"]][:3])
    print("current:", get("/api/app/current"), "worlds:", get("/api/app/worlds")["worlds"], "system:", get("/api/app/system"))
    print("library:", get("/api/app/library"))
    print("check ok:", post("/api/app/check", {"scenario": pre["new_world"]}))
    bad = json.loads(json.dumps(pre["new_world"])); bad["time"]["years"] = -5
    print("check bad:", post("/api/app/check", {"scenario": bad}))
    print("unique:", [(u["id"], u["about"]) for u in get("/api/app/unique?count=2&seed=7")["species"]])
    print("sample:", get("/api/app/sample?foundation=norse&seed=3"))
    meta = post("/api/app/create", {"name": "Test world", "scenario": pre["new_world"], "planet": "earthlike"})
    print("created:", {k: meta[k] for k in ("id", "name", "state", "planet", "stale")})
    wid = meta["id"]
    print("world:", sorted(get(f"/api/app/world?id={wid}")["scenario"]))
    print("rename:", post("/api/app/rename", {"id": wid, "name": "Renamed"})["name"])
    job = post("/api/app/build", {"id": wid})
    for _ in range(200):
        job = get(f"/api/app/job?id={job['id']}")
        if job["state"] != "running":
            break
        time.sleep(0.2)
    print("build:", job)
    meta = get("/api/app/worlds")["worlds"][0]
    print("after build:", {k: meta[k] for k in ("state", "stale", "thumbnail")})
    print("thumbnail:", len(get(f"/api/app/thumbnail?id={wid}", raw=True)), "bytes")
    dup = post("/api/app/duplicate", {"id": wid})
    print("duplicate:", dup["id"], dup["state"])
    print("no world yet:", post("/api/app/history_save", {}))
    print("open:", post("/api/app/open", {"id": wid}))
    w = get("/api/world")
    print("world summary:", w["name"], w["library"], w["cells"])
    post("/api/history/control", {"action": "step", "years": 60})
    for _ in range(600):
        s = get("/api/history/status")
        if not s["playing"] and s["year"] >= 60:
            break
        time.sleep(0.3)
    print("played:", s["year"], s["error"])
    saved = post("/api/app/history_save", {"name": "First"})
    print("saved:", saved)
    post("/api/history/control", {"action": "step", "years": 20})
    for _ in range(600):
        s = get("/api/history/status")
        if not s["playing"] and s["year"] >= 80:
            break
        time.sleep(0.3)
    before = s["year"]
    st = post("/api/app/history_load", {"history": saved["id"]})
    for _ in range(600):
        st = get("/api/history/status")
        if not st["playing"] and not st["starting"] and st["year"] == 60:
            break
        time.sleep(0.3)
    print("loaded:", before, "->", st["year"], st["error"], "histories:", len(get(f"/api/app/histories?id={wid}")["histories"]))
    print("close:", post("/api/app/close", {}), "current:", get("/api/app/current"))
    print("delete dup:", post("/api/app/delete", {"id": dup["id"]}), "delete:", post("/api/app/delete", {"id": wid}))
    print("worlds left:", len(get("/api/app/worlds")["worlds"]))
finally:
    proc.kill()
    proc.wait()
    shutil.rmtree(home, ignore_errors=True)
