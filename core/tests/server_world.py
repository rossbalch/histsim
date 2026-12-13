"""Compares the Rust server's world routes (layers, wind, cell, total, summary) with Python's on one world."""
import json, subprocess, sys, urllib.request
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "legacy" / "python"))
sys.path.insert(0, str(ROOT / "legacy" / "python" / "histsim"))
from histsim import layers, scenario as sc, bundle as bd
from histsim.server import world_summary

name = sys.argv[1] if len(sys.argv) > 1 else "scenarios/poc.toml"
scen = sc.load(ROOT / name)
bundle = bd.Bundle(scen.bundle)
exe = ROOT / "core/target/release/histsim-server.exe"
proc = subprocess.Popen([str(exe), str(ROOT / name), str(ROOT), "0"], stdout=subprocess.PIPE, text=True)
bad = 0
try:
    base = proc.stdout.readline().strip()
    host = base.removeprefix("http://")

    def get(path):
        with urllib.request.urlopen(urllib.request.Request(base + path, headers={"Host": host}), timeout=120) as x:
            return x.read()

    def arrays(path, want, label):
        global bad
        got = np.frombuffer(get(path), "<f4")
        want = np.asarray(want, np.float32).ravel()
        same = got.shape == want.shape and np.array_equal(got, want, equal_nan=True)
        if not same:
            bad += 1
            d = np.nanmax(np.abs(got - want)) if got.shape == want.shape else "shape"
            print("DIFF", label, got.shape, want.shape, d)

    keys = [c["key"] for c in layers.catalogue(bundle)]
    for key in keys:
        if key in ("temp_c", "precip_mm", "wind"):
            for m in (-1, 0, 6):
                arrays(f"/api/layer?key={key}&month={m}", layers.values(bundle, key, m), f"{key} {m}")
        elif key == "resource":
            arrays("/api/layer?key=resource&index=1", layers.values(bundle, key, -1, None, 15, 1), key)
        elif key == "capacity":
            for mask in (0, 15):
                arrays(f"/api/layer?key=capacity&mask={mask}", layers.values(bundle, key, -1, None, mask), f"capacity {mask}")
        else:
            arrays(f"/api/layer?key={key}", layers.values(bundle, key), key)
    arrays("/api/wind?month=-1", layers.wind(bundle, -1), "wind raw") if "wind_u" in bundle else None
    for cell in (0, 777, bundle.cells // 2, bundle.cells - 1, int(bundle["land_cells"][5])):
        a, b = json.loads(get(f"/api/cell?id={cell}")), json.loads(json.dumps(layers.describe(bundle, cell)))
        if a != b:
            bad += 1
            print("DIFF cell", cell, {k: (a.get(k), b.get(k)) for k in set(a) | set(b) if a.get(k) != b.get(k)})
    a, b = json.loads(get("/api/total"))["people"], layers.totals(bundle)
    if abs(a - b) > 1e-6 * b:
        bad += 1
        print("DIFF total", a, b)
    a = json.loads(get("/api/world"))
    b = json.loads(json.dumps(world_summary(scen, bundle), default=lambda v: v.item() if hasattr(v, "item") else str(v)))
    for k in set(a) | set(b):
        if k == "scenario":
            for j in sorted(set(a[k]) | set(b[k])):
                if a[k].get(j) != b[k].get(j):
                    print("scenario differs:", j, a[k].get(j), "|", b[k].get(j))
        elif a.get(k) != b.get(k):
            bad += 1
            print("DIFF world", k)
    print("layers:", len(keys), "checked;", bad, "differences")
finally:
    proc.kill()
    proc.wait()
