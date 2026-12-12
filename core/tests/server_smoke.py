"""Starts the Rust server on a free port, plays a few years and checks the replies' shapes against what the
screens read. Stops the server it started."""
import json, struct, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
exe = ROOT / "core/target/release/histsim-server.exe"
scenario = sys.argv[1] if len(sys.argv) > 1 else "scenarios/poc.toml"
proc = subprocess.Popen([str(exe), str(ROOT / scenario), str(ROOT), "0"], stdout=subprocess.PIPE, text=True)
try:
    base = proc.stdout.readline().strip()
    host = base.removeprefix("http://")

    def get(path):
        r = urllib.request.Request(base + path, headers={"Host": host})
        with urllib.request.urlopen(r, timeout=120) as x:
            return x.read(), x.headers["Content-Type"]

    def post(path, body):
        r = urllib.request.Request(base + path, json.dumps(body).encode(),
                                   {"Content-Type": "application/json", "Origin": base})
        with urllib.request.urlopen(r, timeout=120) as x:
            return json.loads(x.read())

    status = json.loads(get("/api/history/status")[0])
    print("before play:", {k: status[k] for k in ("year", "years", "playing", "frames")})
    post("/api/history/control", {"action": "step", "years": 1100})
    for _ in range(600):
        s = json.loads(get("/api/history/status")[0])
        if not s["playing"] and s["year"] >= 1100:
            break
        time.sleep(0.5)
    print("after step:", {k: s[k] for k in ("year", "playing", "frames", "rate")}, s["series"][-1])
    for key in ("people", "species", "farming", "language", "farmed_since", "headcount", "realm", "faith", "magic", "strain", "cleared", "sea", "under", "mines"):
        data, kind = get(f"/api/history/layer?key={key}")
        values = struct.unpack(f"<{len(data)//4}f", data)
        good = [v for v in values if v == v]
        print(key, len(values), "cells,", len(good), "with values, max", max(good) if good else None)
    ev = json.loads(get("/api/history/events")[0])
    print("events:", len(ev), sorted(ev[-1]) if ev else None)
    net = json.loads(get("/api/history/network?year=800")[0])
    print("network:", net["year"], len(net["places"]), "places", len(net["routes"]), "routes", len(net["ruins"]), "ruins", net["places"][:1], net["routes"][:1] and {k: v for k, v in net["routes"][0].items() if k != "path"})
    rl = json.loads(get("/api/history/realms")[0])
    fl = json.loads(get("/api/history/faiths")[0])
    print("realms:", len(rl), sorted(rl[0]) if rl else None)
    print("faiths:", len(fl), sorted(fl[0]) if fl else None)
    ch = json.loads(get("/api/history/chronicle?most=1000")[0])
    print("chronicle:", len(ch), [(x["year"], x["text"][:90]) for x in ch[:3]], "...", ch[-1]["text"][:140])
    st = json.loads(get("/api/history/story?settlement=0")[0])
    print("story:", st["settlement"], len(st["story"]), (st["story"] or [{}])[-1].get("text"))
    ruin = (net["ruins"] or [None])[0]
    old = json.loads(get("/api/history/story?settlement=0&year=700")[0])
    print("story at 500:", old["year"], len(old["story"]), old["settlement"]["realm"])
    rd = json.loads(get("/api/history/realm?id=0")[0])
    print("realm:", sorted(rd))
    rp = json.loads(get("/api/history/realm?id=0&year=700")[0])
    print("realm at 700:", rp["year"], rp["standing"], len(rp["rulers"]), len(rp["wars"]), rp.get("regime"))
    lg = json.loads(get("/api/history/languages")[0]); tr = json.loads(get("/api/history/tree")[0])
    print("languages:", len(lg), lg[0], "tree:", len(tr), tr[0])
    hc = struct.unpack("<160001f", get("/api/history/layer?key=headcount")[0])
    best = max(range(len(hc)), key=lambda i: hc[i] if hc[i] == hc[i] else -1)
    pl = json.loads(get(f"/api/history/place?cell={best}")[0])
    print("place:", pl)
    print("land:", {k: (v if k == "year" else len(v)) for k, v in json.loads(get("/api/history/land")[0]).items()})
    ids = ",".join(str(x["id"]) for x in lg[:2])
    w = json.loads(get(f"/api/history/words?ids={ids}&count=5")[0])
    print("words:", w["meanings"], [c["words"] for c in w["languages"]], w["pairs"])
    ph = json.loads(get(f"/api/history/phrase?id={lg[0]['id']}&text=the+big+man+sees+the+river")[0])
    print("phrase:", ph["text"], ph["gloss"], ph["grammar"][:2])
    ec = json.loads(get("/api/history/economy")[0])
    print("economy:", ec["enabled"], ec["places"], len(ec["techs"]), ec["techs"][0] if ec["techs"] else None)
    if ec["enabled"]:
        known = [t for t in ec["techs"] if t["places"]][:1]
        th = json.loads(get(f"/api/history/tech_places?tech={known[0]['id']}")[0]) if known else None
        print("tech_places:", th and (len(th["places"]), th["places"][:1]))
        print("place_economy:", json.loads(get("/api/history/place_economy?settlement=0")[0]))
        print("place_economy@700:", json.loads(get("/api/history/place_economy?settlement=0&year=700")[0]))
        wv = struct.unpack("<160001f", get("/api/history/wealth")[0]); gv = [v for v in wv if v == v]
        print("wealth:", len(gv), min(gv), max(gv))
    for name in ("climate", "regimes", "marks", "life", "seafaring"):
        v = json.loads(get(f"/api/history/{name}")[0])
        print(name + ":", {k: (len(x) if isinstance(x, (list, dict)) else x) for k, x in v.items()})
    rv = [x for x in struct.unpack("<160001f", get("/api/history/regime_layer")[0]) if x == x and x > 0]
    print("regime_layer:", len(rv), sorted(set(rv)))
    cd = json.loads(get("/api/history/cards?most=3")[0])
    print("cards:", cd["enabled"], cd.get("summary"), [(c["name"], c["rarity"], c["calling"], c["motto"] and c["motto"]["text"]) for c in cd["cards"]])
    if cd["cards"]:
        cc = json.loads(get(f"/api/history/card?id={cd['cards'][0]['id']}")[0])
        print("card life:", len(cc["life"]), cc["life"][:2], len(cc["bonds"]))
    for kind in ("eruption", "curse_winter", "wild_surge", "drought", "plague", "earthquake", "tsunami", "flood", "sundering"):
        st = json.loads(get(f"/api/history/sites?kind={kind}")[0])
        print("sites", kind, len(st), st[:1])
    try:
        post("/api/history/control", {"action": "trigger", "year": 1103, "event": {"type": "nonsense"}})
    except urllib.error.HTTPError as e:
        print("bad event ->", e.code, e.read()[:100])
    before = len(json.loads(get("/api/history/events")[0]))
    for ev_ in ({"type": "earthquake", "size": 4}, {"type": "plague", "size": 3}, {"type": "eruption"}):
        print("trigger", post("/api/history/control", {"action": "trigger", "year": 1102, "event": ev_}))
    post("/api/history/control", {"action": "step", "years": 5})
    for _ in range(200):
        s = json.loads(get("/api/history/status")[0])
        if not s["playing"] and s["year"] >= 1105:
            break
        time.sleep(0.5)
    evs = json.loads(get("/api/history/events")[0])
    print("events after triggers:", before, "->", len(evs), [(e["year"], e["type"]) for e in evs if e["year"] == 1102])
    try:
        get("/api/history/layer?key=nonsense")
    except urllib.error.HTTPError as e:
        print("bad key ->", e.code, e.read())
    try:
        urllib.request.urlopen(urllib.request.Request(base + "/api/history/status", headers={"Host": "evil.example"}))
    except urllib.error.HTTPError as e:
        print("wrong host ->", e.code)
    print("page:", len(get("/")[0]), "bytes;", "lat:", len(get("/api/lat")[0]), "bytes")
finally:
    proc.kill()
    proc.wait()
