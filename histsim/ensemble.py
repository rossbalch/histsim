"""Many histories of one world: how much of what a run shows is the rules, and how much is chance?

    python -m histsim ensemble scenarios/poc.toml --seeds 6 [--years 4000] [--workers 3] [--out report.md]

Each seed is a separate run (its own process); the table gives each measure for every seed with the mean, spread and
range. Judge a rule by the spread across seeds, not by one run.
"""

from __future__ import annotations

import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

KEY_TECHS = ("smelting", "bronze-working", "iron-working", "steelmaking", "papermaking", "minting", "shipbuilding")


def gini(values) -> float:
    x = np.sort(np.asarray(values, float))
    n = x.size
    if n == 0 or x.sum() <= 0:
        return 0.0
    return float((2 * np.arange(1, n + 1) - n - 1).dot(x) / (n * x.sum()))


def measure(sim) -> dict:
    """What one finished run looks like, as plain numbers."""
    places, realms = sim.settlements, sim.realms
    ids = places.living_ids()
    size = np.asarray(places.size)[ids] if ids.size else np.zeros(0)
    out = {
        "year": int(sim.year),
        "people (millions)": float(sim.peoples.pop.sum()) / 1e6,
        "languages": len(sim.tongues.languages()),
        "places": int(ids.size),
        "size gini": gini(size),
        "top 10% share": float(np.sort(size)[::-1][:max(1, ids.size // 10)].sum() / size.sum()) if ids.size else 0.0,
    }
    if realms is not None:
        out["realms standing"] = sum(r["ended"] is None for r in realms.realm_list)
        out["realms ever"] = len(realms.realm_list)
        out["wars"] = len(realms.war)
        reasons: dict[str, int] = {}
        for war in realms.war:
            for w in war.get("why", []):
                key = "covets" if w.startswith("covets") else w
                reasons[key] = reasons.get(key, 0) + 1
        names = [s["id"] for s in sim.scenario.species]
        for k, name in enumerate(names):
            out[f"realms ever: {name}"] = sum(1 for r in realms.realm_list if r["species"] == k)
        for key in ("stronger", "other faith", "lost lands", "rich neighbour", "covets", "better arms", "feud"):
            out[f"wars: {key}"] = reasons.get(key, 0)
        if getattr(realms, "politics", None) is not None:
            from .sim.politics import REGIMES, STANCES
            living = [x for x in realms.realm_list if x["ended"] is None]
            for ident in REGIMES:
                out[f"realms: regime {ident}"] = sum(1 for x in living if x.get("regime") == ident)
            for ident in STANCES:
                out[f"realms: stance {ident}"] = sum(1 for x in living if x.get("stance") == ident)
            out["realms: treasury at or below zero (share)"] = (
                sum(1 for x in living if x.get("treasury", 0.0) <= 0.0) / len(living)) if living else 0.0
            out["realms: mean treasury (years of income)"] = float(np.mean(
                [x["treasury"] / x["income"] for x in living if x.get("income", 0) > 0] or [0.0]))
            kinds: dict[str, int] = {}
            for a in realms.annals.log:
                kinds[a["kind"]] = kinds.get(a["kind"], 0) + 1
            for key, label in (("regime_changed", "regime changes"), ("stance_changed", "stance changes"), ("coup", "coups"),
                               ("marriage", "marriages"), ("bankruptcy", "bankruptcies"), ("defection", "defections"),
                               ("tribute", "tributes and bribes"), ("hired", "hirings of swords")):
                out[label] = kinds.get(key, 0)
            # how each order fares (standing realms): mean wealth of their towns, technologies at the capital
            E = getattr(sim, "economy", None)
            if E is not None:
                for ident in REGIMES:
                    mine = [realms.politics.development(x) for x in living if x.get("regime") == ident]
                    wealth = [d["mean_wealth"] for d in mine if "mean_wealth" in d]
                    techs = [d["techs_at_capital"] for d in mine if "techs_at_capital" in d]
                    out[f"development: wealth, {ident}"] = float(np.mean(wealth)) if wealth else None
                    out[f"development: technologies, {ident}"] = float(np.mean(techs)) if techs else None
            for ident in REGIMES:
                out[f"realms ever: regime {ident}"] = sum(1 for x in realms.realm_list if any(l[1] == ident for l in x.get("regime_log", ())))
            for ident in STANCES:
                out[f"realms ever: stance {ident}"] = sum(1 for x in realms.realm_list if any(l[1] == ident for l in x.get("stance_log", ())))
            out["successions by claim"] = sum(1 for a in realms.annals.log if a["kind"] == "crowned" and a["figures"].get("how") == "claim")
            for key in ("plunder", "hire", "raid", "expansion"):
                out[f"wars: {key}"] = reasons.get(key, 0)
            out["wars: a side hired swords (not a reason)"] = sum(1 for w in realms.war if w.get("hired"))
            out["colonial joins"] = sum(1 for a in realms.annals.log if a["kind"] == "joined" and a["figures"].get("how") == "colony")
            out["plunder carried off at a peace"] = sum(1 for a in realms.annals.log if a["kind"] == "tribute" and a["figures"].get("how") == "plunder")
    if sim.economy is not None and ids.size:
        e = sim.economy
        ids = ids[ids < e.wealth.size]              # (a place founded since the economy's last update has no row yet)
        out["wealth sd"] = float(e.wealth[ids].std())
        out["wealth gini"] = gini(e.wealth[ids])
        for t in KEY_TECHS:
            if t in e.tix:
                out[f"places knowing {t}"] = int(e.known[e.tix[t], ids].sum())
                year = e.first.get(t, {}).get("year")
                out[f"first {t}"] = int(year) if year is not None else None
    if realms is not None:                       # every annals kind, by name (docs/archive/contracts-round5.md)
        kinds: dict[str, int] = {}
        for a in realms.annals.log:
            kinds[a["kind"]] = kinds.get(a["kind"], 0) + 1
        for k in sorted(kinds):
            out[f"annals: {k}"] = kinds[k]
    out.update(stylized(sim))
    if getattr(sim, "characters", None) is not None:
        s = sim.characters.summary()
        out["cards"] = s["cards"]
        out["cards: ruler"] = s["callings"].get("ruler", 0)
        out["cards: rare or better"] = sum(v for k, v in s["rarity"].items() if k in ("rare", "epic", "legendary"))
        out["bonds"] = s["bonds"]
    return out


# ── real-history benchmarks (docs/reference/benchmarks.md): the same quantities measured on a run ─────────────────────────
TOWN_MIN = 5000              # people: a town for the urbanisation share (Bairoch's threshold)
RANK_TOP = 100               # the largest places the rank-size slope is fitted to (the upper tail, as Zipf's law is)
SPREAD_SHARE = 0.5           # a technology has spread when this share of living places knows it
SPREAD_TOWN = 1000           # people: the towns-only spread lag counts places of at least this size

# measure -> (low, high, what the range stands for). A run is "within", "below" or "above".
BENCHMARKS = {
    "bench: rank-size exponent": (0.8, 1.3, "Zipf exponent of the rank-size rule; about 1 (Soo 2005: mean 1.1; pre-industrial Europe flatter)"),
    "bench: primacy (largest / second town of a realm)": (1.5, 4.0, "Jefferson 1939: the primate city is two to three times the second"),
    "bench: urban share (towns of 5000+)": (0.05, 0.15, "Bairoch 1988, de Vries 1984: 5-15 % in pre-industrial societies"),
    "bench: realm lifetime median (years)": (80, 300, "Arbesman 2011: empire lifetimes roughly exponential, mean about 220 years"),
    "bench: realms ended within 100 years (share)": (0.25, 0.65, "an exponential with mean 150-250 years: 33-49 % end within a century"),
    "bench: wars per realm-century": (1.0, 10.0, "Levy 1983: great powers began about 9 wars a century; lesser states fewer"),
    "bench: tech spread lag median (years)": (200, 1500, "bronze about 1,000-1,500 years, iron 500-800 across Eurasia; printing 50"),
    "bench: tech spread lag median, towns of 1000+ (years)": (200, 1500, "the same, counted over places of 1,000+ only (historical spread is told of towns)"),
    "bench: worst plague deaths (share)": (0.25, 0.6, "Black Death 1346-53: 30-50 % of Europe (Benedictow 2004 up to 60 %)"),
    "bench: famines per realm-century": (0.5, 3.0, "Ó Gráda 2009, Campbell 2010: a major famine every few decades in a pre-modern state"),
}


def _people_at(sim, year) -> float:
    frames = getattr(sim, "frames", {}) or {}
    ys = [y for y in frames if y <= year]
    if ys:
        people = (frames[max(ys)].get("summary") or {}).get("people")
        if people:
            return float(sum(people))
    return float(np.asarray(sim.peoples.pop).sum())


def rank_size(sizes) -> float | None:
    """Zipf exponent: minus the slope of log size on log rank over the largest RANK_TOP places (None: too few)."""
    x = np.sort(np.asarray(sizes, float))[::-1]
    x = x[x > 0][:RANK_TOP]
    if x.size < 10:
        return None
    slope = np.polyfit(np.log(np.arange(1, x.size + 1)), np.log(x), 1)[0]
    return float(-slope)


def spread_lags(sim, min_size: float = 0) -> dict:
    """Years from a technology's first find to the first recorded frame in which SPREAD_SHARE of living places know it,
    for each technology that got so far (read from the frames' economy part). min_size > 0: count only the places of
    at least that many people (the towns-only lag; read from the frames' per-place `know` bits)."""
    e = getattr(sim, "economy", None)
    frames = getattr(sim, "frames", {}) or {}
    if e is None or not frames:
        return {}
    out = {}
    years = sorted(frames)
    for t, info in e.first.items():
        if t not in e.tix or info.get("year") is None or info["year"] <= 0:
            continue                                     # (a founding skill has no spread to time)
        i = e.tix[t]
        for y in years:
            if y < info["year"]:
                continue
            econ, places = frames[y].get("econ"), frames[y].get("places")
            if econ is None or places is None or len(econ["tech_places"]) <= i:
                continue
            if min_size > 0:
                know = econ.get("know")
                if know is None:
                    continue
                town = np.asarray(places["size"], float) >= min_size
                n = int(town.sum())
                bits = np.unpackbits(np.asarray(know, np.uint8)[town], axis=1) if n else None
                have = int(bits[:, i].sum()) if n and bits.shape[1] > i else 0
            else:
                n, have = len(places["id"]), econ["tech_places"][i]
            if n and have / n >= SPREAD_SHARE:
                out[t] = int(y - info["year"])
                break
    return out


def stylized(sim) -> dict:
    """The quantities of docs/reference/benchmarks.md, measured on one run (None where the run cannot give them)."""
    out: dict = {}
    places, realms = sim.settlements, sim.realms
    ids = places.living_ids()
    size = np.asarray(places.size, float)[ids] if ids.size else np.zeros(0)
    people = float(np.asarray(sim.peoples.pop).sum())
    out["bench: rank-size exponent"] = rank_size(size)
    out["bench: urban share (towns of 5000+)"] = float(size[size >= TOWN_MIN].sum() / people) if people > 0 else None
    out["bench: largest town share of town people"] = float(size.max() / size.sum()) if size.size and size.sum() > 0 else None
    year = int(sim.year)
    if realms is not None:
        ratios = []
        owner = np.asarray(realms.owner)
        for r in realms.realm_list:
            if r["ended"] is not None:
                continue
            mine = np.flatnonzero(owner == r["id"])
            mine = mine[mine < len(places.size)]
            s = np.sort(np.asarray(places.size, float)[mine])[::-1]
            s = s[s > 0]
            if s.size >= 3 and s[1] > 0:
                ratios.append(s[0] / s[1])
        out["bench: primacy (largest / second town of a realm)"] = float(np.median(ratios)) if ratios else None
        lives = np.array([r["ended"] - r["founded"] for r in realms.realm_list if r["ended"] is not None], float)
        out["bench: realms ended"] = int(lives.size)
        out["bench: realm lifetime median (years)"] = float(np.median(lives)) if lives.size else None
        out["bench: realm lifetime mean (years)"] = float(lives.mean()) if lives.size else None
        out["bench: realm lifetime quartiles (years)"] = (
            f"{np.percentile(lives, 25):.0f}-{np.percentile(lives, 75):.0f}" if lives.size >= 4 else None)
        out["bench: realms ended within 100 years (share)"] = float((lives < 100).mean()) if lives.size else None
        centuries = sum(((r["ended"] if r["ended"] is not None else year) - r["founded"]) for r in realms.realm_list) / 100
        out["bench: realm-centuries"] = round(float(centuries), 1)
        out["bench: wars per realm-century"] = 2 * len(realms.war) / centuries if centuries > 0 else None
        log = realms.annals.log
        famines = sum(1 for a in log if a["kind"] == "famine")
        out["bench: famines per century (world)"] = famines / max(year / 100, 1e-9)
        out["bench: famines per realm-century"] = famines / centuries if centuries > 0 else None
        worst = 0.0
        for a in log:
            if a["kind"] == "plague":
                f = a.get("figures", {})
                dead = next((f[k] for k in ("dead", "killed", "deaths") if isinstance(f.get(k), (int, float))), 0)
                share = f.get("share") if isinstance(f.get("share"), (int, float)) else dead / max(_people_at(sim, a["year"]), 1.0)
                worst = max(worst, float(share))
    else:
        worst = 0.0
    for ev in getattr(getattr(sim, "events", None), "log", []) or []:       # the events module's own plagues
        if ev.get("type") == "plague":
            dead = (ev.get("effects") or {}).get("deaths", 0) or 0
            worst = max(worst, float(dead) / max(_people_at(sim, ev["year"]), 1.0))
    out["bench: worst plague deaths (share)"] = worst
    lags = spread_lags(sim)
    out["bench: technologies spread to half the places"] = len(lags)
    out["bench: tech spread lag median (years)"] = float(np.median(list(lags.values()))) if lags else None
    towns = spread_lags(sim, SPREAD_TOWN)
    out["bench: technologies spread to half the towns (1000+)"] = len(towns)
    out["bench: tech spread lag median, towns of 1000+ (years)"] = float(np.median(list(towns.values()))) if towns else None
    for t in KEY_TECHS:
        if t in lags:
            out[f"bench: spread lag {t} (years)"] = lags[t]
    return out


def verdict(value, low, high) -> str:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value != value:
        return "no data"
    return "below" if value < low else "above" if value > high else "within"


def score(rows: list[dict]) -> str:
    """The scoring table: each benchmark's range, the value of each seed and their mean, and whether the mean falls
    within, below or above it (with how many seeds fall within)."""
    lines = ["| benchmark | range | " + " | ".join(f"seed {r.get('seed', i)}" for i, r in enumerate(rows))
             + " | mean | verdict | seeds within | source |",
             "|---|---|" + "---|" * (len(rows) + 4)]
    fmt = lambda v: "-" if not isinstance(v, (int, float)) or isinstance(v, bool) else f"{v:.3g}"
    for key, (low, high, why) in BENCHMARKS.items():
        vals = [r.get(key) for r in rows]
        nums = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v]
        mean = sum(nums) / len(nums) if nums else None
        within = sum(1 for v in nums if low <= v <= high)
        lines.append(f"| {key.removeprefix('bench: ')} | {low:g}-{high:g} | " + " | ".join(fmt(v) for v in vals)
                     + f" | {fmt(mean)} | {verdict(mean, low, high)} | {within}/{len(nums)} | {why} |")
    return "\n".join(lines)


def run_one(job: tuple) -> dict:
    """One seed (a top-level function, so that it can run in another process)."""
    scenario_path, seed, years = job
    from dataclasses import replace
    from .bundle import Bundle
    from .scenario import load
    from .sim.engine import Simulation

    scenario = load(scenario_path)
    sim = Simulation(scenario, Bundle(scenario.bundle), seed=seed)
    sim.run(int(years or scenario.time["years"]))
    result = measure(sim)
    result["seed"] = seed
    result["digest"] = sim.digest()[:16]
    return result


def table(rows: list[dict]) -> str:
    keys = [k for k in rows[0] if k not in ("seed", "digest")]
    lines = ["| measure | " + " | ".join(f"seed {r['seed']}" for r in rows) + " | mean | sd | min | max |",
             "|---|" + "---|" * (len(rows) + 4)]
    for k in keys:
        vals = [r.get(k) for r in rows]
        nums = [v for v in vals if isinstance(v, (int, float))]
        fmt = lambda v: "-" if v is None else (f"{v:.3g}" if isinstance(v, float) else str(v))
        if nums:
            mean = sum(nums) / len(nums)
            sd = math.sqrt(sum((v - mean) ** 2 for v in nums) / len(nums))
            tail = [fmt(mean), fmt(sd), fmt(min(nums)), fmt(max(nums))]
        else:
            tail = ["-"] * 4
        lines.append(f"| {k} | " + " | ".join(fmt(v) for v in vals) + " | " + " | ".join(tail) + " |")
    return "\n".join(lines)


def ensemble(scenario_path: str, seeds, years: int | None = None, workers: int = 3, out: str | None = None) -> str:
    seeds = list(seeds)
    jobs = [(str(scenario_path), s, years) for s in seeds]
    if workers > 1 and len(jobs) > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            rows = list(pool.map(run_one, jobs))
    else:
        rows = [run_one(j) for j in jobs]
    text = (f"# {Path(scenario_path).stem}: {len(rows)} histories, {rows[0]['year']} years\n\n" + table(rows) + "\n\n"
            "## Against real history (docs/reference/benchmarks.md)\n\n" + score(rows) + "\n")
    if out:
        Path(out).write_text(text, encoding="utf-8")
        Path(out).with_suffix(".json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return text
