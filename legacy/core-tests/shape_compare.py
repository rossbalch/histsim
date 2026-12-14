"""Compare the shapes (keys and kinds of values, not the values) of the Python server's JSON with the Rust server's, after
both have run the same years. Needs both servers: python -m histsim serve scenarios/poc.toml --port 8766, and
histsim-server scenarios/poc.toml . 8765.   python legacy/core-tests/shape_compare.py [years]"""
import json, sys, time, urllib.error, urllib.request

YEARS = int(sys.argv[1]) if len(sys.argv) > 1 else 300
A, B = "http://127.0.0.1:8766", "http://127.0.0.1:8765"   # python, rust

def call(base, path, body=None):
    host = base.removeprefix("http://")
    h = {"Host": host}
    if body is not None:
        h |= {"Content-Type": "application/json", "Origin": base, "X-Histsim": "1"}
    req = urllib.request.Request(base + path, json.dumps(body).encode() if body is not None else None, h)
    try:
        r = urllib.request.urlopen(req, timeout=300)
        data = r.read()
        return r.status, (json.loads(data) if "json" in r.headers.get("Content-Type", "") else data)
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200]

def kind(v):
    return "num" if isinstance(v, (int, float)) and not isinstance(v, bool) else type(v).__name__

def diff(a, b, path, out):
    if a is None or b is None:
        return
    if kind(a) != kind(b):
        out.append(f"{path}: python {kind(a)} / rust {kind(b)}")
    elif isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a: out.append(f"{path}.{k}: only in rust")
            elif k not in b: out.append(f"{path}.{k}: only in python")
            else: diff(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(a, list) and a and b:
        diff(a[0], b[0], path + "[]", out)
    elif isinstance(a, list) and bool(a) != bool(b):
        out.append(f"{path}: python {'empty' if not a else 'has items'} / rust {'empty' if not b else 'has items'}")

for base in (A, B):
    call(base, "/api/history/control", {"action": "step", "years": YEARS})
for base in (A, B):
    while True:
        s = call(base, "/api/history/status")[1]
        if s["year"] >= YEARS and not s["playing"]: break
        time.sleep(0.5)

routes = ["/api/world", "/api/history/status", "/api/history/events", "/api/history/network", "/api/history/realms",
          "/api/history/faiths", "/api/history/chronicle", "/api/history/languages", "/api/history/tree", "/api/history/land",
          "/api/history/climate", "/api/history/regimes", "/api/history/marks", "/api/history/life", "/api/history/cards",
          "/api/history/economy", "/api/history/tech_places", "/api/history/seafaring", "/api/history/sites?kind=eruption",
          "/api/history/realm?id=0", "/api/history/story?settlement=0", "/api/history/words?ids=0,1",
          "/api/history/phrase?id=0&text=the+river+is+cold", "/api/history/place_economy?settlement=0",
          "/api/history/card?id=0", "/api/history/place?cell=20000",
          "/api/history/society?lat=-40&lon=60&deg=20", "/api/history/society?lat=40&lon=0&deg=30",
          "/api/history/town?settlement=0"]
for r in routes:
    (sa, a), (sb, b) = call(A, r), call(B, r)
    if sa != sb:
        print(f"{r}: status python {sa} / rust {sb}  {a if sa != 200 else ''} {b if sb != 200 else ''}"); continue
    out = []
    if sa == 200 and isinstance(a, (dict, list)):
        diff(a, b, "", out)
    print(f"{r}: {'same shape' if not out else ''}")
    for line in out[:12]: print("    ", line)
