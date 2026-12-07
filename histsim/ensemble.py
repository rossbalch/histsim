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
        out["wealth sd"] = float(e.wealth[ids].std())
        out["wealth gini"] = gini(e.wealth[ids])
        for t in KEY_TECHS:
            if t in e.tix:
                out[f"places knowing {t}"] = int(e.known[e.tix[t], ids].sum())
                year = e.first.get(t, {}).get("year")
                out[f"first {t}"] = int(year) if year is not None else None
    if getattr(sim, "characters", None) is not None:
        s = sim.characters.summary()
        out["cards"] = s["cards"]
        out["cards: ruler"] = s["callings"].get("ruler", 0)
        out["cards: rare or better"] = sum(v for k, v in s["rarity"].items() if k in ("rare", "epic", "legendary"))
        out["bonds"] = s["bonds"]
    return out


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
    text = f"# {Path(scenario_path).stem}: {len(rows)} histories, {rows[0]['year']} years\n\n" + table(rows) + "\n"
    if out:
        Path(out).write_text(text, encoding="utf-8")
        Path(out).with_suffix(".json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return text
