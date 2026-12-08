"""Recipes, the economy's knowledge, supply and wealth, and their reach into trade, settlements and war."""

import dataclasses
import tempfile
import unittest
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.scenario import ScenarioError
from histsim.sim import commodities as K
from histsim.sim import economy as E
from histsim.sim import industry as I
from histsim.sim.engine import Simulation

POC = scenario.ROOT / "scenarios" / "poc.toml"


class Recipes(unittest.TestCase):
    def test_every_recipe_is_well_formed_and_ordered(self):
        ids = [r.id for r in I.RECIPES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertFalse(set(ids) & set(K.BY_ID), "a recipe shares an id with a raw good")
        for r in I.RECIPES:
            self.assertIn(r.tech, K.TECH_BY_ID, r.id)
            self.assertIn(r.value, range(1, 6), r.id)
            self.assertTrue(0 <= r.bulk <= 1 and 0 <= r.perishable <= 1, r.id)
            for item in r.inputs:
                for y in (item if isinstance(item, tuple) else (item,)):
                    self.assertTrue(y == I.FUEL or y in K.BY_ID or I.ORDER.get(y, 10 ** 6) < I.ORDER[r.id], f"{r.id} needs {y}")

    def test_nothing_is_made_before_its_materials_can_be_had(self):
        for r in I.RECIPES:
            ages = []
            for item in r.inputs:
                alt = [y for y in (item if isinstance(item, tuple) else (item,)) if y in K.BY_ID]
                if alt:
                    ages.append(min(K.age_of(K.BY_ID[y]) for y in alt))
            self.assertLessEqual(max(ages, default=0), K.AGES.index(K.AGES[K.TECH_BY_ID[r.tech].age]) + 1, r.id)

    def test_the_metal_staircase(self):
        by = I.BY_ID
        self.assertEqual(sorted(x for x in (by["arms_bronze"].arms, by["arms_iron"].arms, by["arms_steel"].arms,
                                            by["enchanted"].arms, by["wyrmarmour"].arms)),
                         [by["arms_bronze"].arms, by["arms_iron"].arms, by["arms_steel"].arms, by["enchanted"].arms,
                          by["wyrmarmour"].arms])
        self.assertIn("tin", by["bronze"].inputs)                    # tin lies far from copper: bronze is a trade
        self.assertIn(I.FUEL, by["bronze"].inputs)
        self.assertIn(I.FUEL, by["ironware"].inputs)                 # the furnace goes to the wood
        self.assertGreater(by["charcoal"].bulk, 0.8)
        self.assertLess(K.TECH_BY_ID["bronze-working"].age, K.TECH_BY_ID["iron-working"].age)

    def test_every_technology_does_something(self):
        used = {r.tech for r in I.RECIPES} | {u for t in K.TECHS for u in t.requires} | {K.tech_of(c) for c in K.TREE}
        for t in K.TECHS:
            if t.id != "foraging":
                self.assertTrue(t.opens or t.fx or t.id in used, t.id)

    def test_the_gaps_name_prerequisites(self):
        for tech, (first, gap) in E.GAPS.items():
            self.assertIn(first, K.TECH_BY_ID[tech].requires, tech)
            self.assertGreater(gap, 0)
        self.assertEqual(E.GAPS["iron-working"], ("bronze-working", 150))
        self.assertIn("steelmaking", E.GAPS)

    def test_new_goods_are_made_from_the_new_animals(self):
        by = I.BY_ID
        self.assertEqual(by["woolcloth"].inputs, ("wool",))
        self.assertIn("hides", by["leather"].inputs)
        self.assertEqual(by["cheese"].inputs, ("milk",))
        self.assertTrue(any("tallow" in (x if isinstance(x, tuple) else (x,)) for x in by["candles"].inputs))
        self.assertTrue(any("beaver" in (x if isinstance(x, tuple) else (x,)) for x in by["furs"].inputs))
        for name in ("scroll", "book", "printedbook", "lenses", "clock", "cart", "felt", "ink"):
            self.assertIn(name, by)


class Rivers(unittest.TestCase):
    """A river hop with the discharge for a barge and gentle land costs much less than the same distance over plain."""

    @classmethod
    def setUpClass(cls):
        from histsim.sim.world import World
        cls.w = World(Bundle(scenario.ROOT / "worlds" / "poc"))

    def test_navigable_hops_are_cheap_both_ways(self):
        from histsim.sim import world as W
        w = self.w
        nav = w.edge_nav
        self.assertGreater(int(nav.sum()), 1000)
        self.assertFalse((nav & w.edge_sea).any())
        ratio = w.edge_travel / np.maximum(w.edge_km, 1e-9)
        self.assertTrue(np.all(ratio[nav] <= W.NAV_FACTOR + 1e-9))
        self.assertTrue((w.river_q[w.edge_src[nav]] >= W.NAV_Q).all() and (w.river_q[w.edge_dst[nav]] >= W.NAV_Q).all())
        plain = ~w.edge_sea & ~nav & (w.slope[w.edge_src] <= W.NAV_SLOPE) & (w.slope[w.edge_dst] <= W.NAV_SLOPE) & ~w.ice[w.edge_src]
        self.assertGreater(float(np.median(ratio[plain])), 3.0 * float(np.median(ratio[nav])))
        # the same in both directions (every edge has a twin)
        key = w.edge_src * w.size + w.edge_dst
        twin = np.searchsorted(key, w.edge_dst * w.size + w.edge_src)
        self.assertTrue(np.array_equal(w.edge_nav[twin], nav))
        self.assertTrue(np.allclose(w.edge_travel[twin], w.edge_travel))

    def test_a_river_route_is_cheaper_than_land_of_the_same_distance(self):
        from histsim.sim import world as W
        w = self.w
        nav = np.flatnonzero(w.edge_nav)
        e = int(nav[len(nav) // 2])
        km = w.edge_km[e]
        flat = np.flatnonzero(~w.edge_sea & ~w.edge_nav & (np.abs(w.edge_km - km) < 0.15 * km) & (w.slope[w.edge_src] < 3) & (w.slope[w.edge_dst] < 3))
        self.assertGreater(flat.size, 0)
        self.assertLess(float(w.edge_travel[e]), 0.5 * float(np.median(w.edge_travel[flat])))


class Gating(unittest.TestCase):
    """No place ever knows a technology whose prerequisites it does not know, whatever the way it learned it."""
    YEARS = (1400, 1900, 2400)

    def test_no_place_knows_what_it_has_no_right_to(self):
        sim = Simulation(scenario.load(POC), Bundle(scenario.ROOT / "worlds" / "poc"), seed=2)
        e = sim.economy
        for stop in self.YEARS:
            sim.run(stop - sim.year)
            self.assertTrue(e.known.any(), stop)
            for t in K.TECHS:
                for need in t.requires:
                    bad = e.known[e.tix[t.id]] & ~e.known[e.tix[need]]
                    self.assertFalse(bad.any(), f"year {stop}: {int(bad.sum())} places know {t.id} but not {need}")
            self.assertTrue(((e.since > 0) <= e.known).all())

    def test_a_loss_takes_everything_resting_on_it(self):
        sim = Simulation(scenario.load(POC), Bundle(scenario.ROOT / "worlds" / "poc"), seed=2)
        e = sim.economy
        known = np.zeros((e.T, 1), bool)
        for t in ("foraging", "farming", "herding", "tanning", "riding", "carpentry", "pottery", "wheel", "weaving"):
            known[e.tix[t]] = True
        self.assertTrue(np.array_equal(e._close(known), known))
        known[e.tix["carpentry"]] = False                     # lose carpentry: the wheel goes (and shipbuilding would)
        closed = e._close(known)
        self.assertFalse(closed[e.tix["wheel"]].any())
        self.assertTrue(closed[e.tix["riding"]].all() and closed[e.tix["weaving"]].all())
        known[e.tix["wheel"]] = True
        known[e.tix["roads"]] = True                          # roads rest on the wheel, surveying and quarrying: all missing
        self.assertFalse(e._close(known)[e.tix["roads"]].any())


class Setup(unittest.TestCase):
    def test_economy_needs_trade_and_knows_its_keys(self):
        text = POC.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as folder:
            for bad, why in (("[trade]\r\nenabled = true", "[trade]\r\nenabled = false"), ("[economy]\r\nenabled = true", "[economy]\r\nenabled = true\r\nfoo = 1")):
                path = Path(folder) / "bad.toml"
                src = text.replace("\r\n", "\n").replace("\n", "\r\n")
                if bad not in src:
                    self.skipTest("poc.toml has no [trade] enabled line to flip")
                path.write_text(src.replace(bad, why, 1), encoding="utf-8")
                with self.assertRaises(ScenarioError, msg=why):
                    scenario.load(path)

    def test_the_main_scenario_has_it_on(self):
        self.assertTrue(scenario.load(POC).economy["enabled"])


class OnARun(unittest.TestCase):
    YEARS = 1800

    @classmethod
    def setUpClass(cls):
        cls.scenario = scenario.load(POC)
        cls.bundle = Bundle(scenario.ROOT / "worlds" / "poc")
        cls.sim = Simulation(cls.scenario, cls.bundle, seed=1)
        cls.sim.run(cls.YEARS)

    def test_wealth_arms_and_knowledge_are_sane(self):
        e, s = self.sim.economy, self.sim.settlements
        ids = s.living_ids()
        self.assertGreater(ids.size, 20)
        self.assertTrue(((e.wealth[ids] >= 0) & (e.wealth[ids] <= 1)).all())
        self.assertTrue((e.arms >= 0).all())
        self.assertTrue(e.known[e.tix["foraging"], ids].all())
        self.assertTrue(e.known[e.tix["farming"], ids].any())
        self.assertGreater(float(e.wealth[ids].std()), 0.03)             # places differ
        self.assertTrue(np.allclose(s.wealth[ids], e.wealth[ids]))       # and settlements were told

    def test_the_richer_places_are_the_bigger(self):
        e, s = self.sim.economy, self.sim.settlements
        ids = s.living_ids()
        a, b = np.argsort(np.argsort(e.wealth[ids])), np.argsort(np.argsort(s.size[ids]))
        self.assertGreater(float(np.corrcoef(a, b)[0, 1]), 0.1)

    def test_trade_reads_what_places_make(self):
        e = self.sim.economy
        ids = self.sim.settlements.living_ids()[:6]
        c = e.complement(ids[:3], ids[3:6])
        self.assertTrue(((c >= 0) & (c <= 1)).all())
        self.assertEqual(float(e.complement(ids[:1], ids[:1])[0]), 0.0)
        self.assertTrue(np.allclose(e.complement(ids[:3], ids[3:6]), e.complement(ids[3:6], ids[:3])))

    def test_replay_from_a_keyframe_is_identical(self):
        other = self.sim.fork(1500)
        other.run(self.YEARS - 1500)
        self.assertEqual(other.digest(), self.sim.digest())

    def test_the_effects_read_what_places_know(self):
        e, s = self.sim.economy, self.sim.settlements
        ids = s.living_ids()
        for name in K.EFFECTS:
            fx = e.effect(name)
            self.assertEqual(fx.shape, (e.known.shape[1],))
            self.assertTrue(((fx >= 0) & (fx <= E.FX_CAP[name] + 1e-9)).all(), name)
        # a place that knows more has more of an effect, and a place gone has none
        most = ids[int(np.argmax(e.known[:, ids].sum(0)))]
        least = ids[int(np.argmin(e.known[:, ids].sum(0)))]
        self.assertGreaterEqual(float(e.effect("learning")[most]), float(e.effect("learning")[least]))
        dead = np.setdiff1d(np.arange(e.known.shape[1]), ids)
        if dead.size:
            self.assertTrue((e.effect("farm")[dead] == 0).all())
        row = e.row_effect("farm", self.sim.trade.territory)
        self.assertEqual(row.shape, (self.sim.world.size,))
        self.assertTrue((row >= 0).all())
        self.assertEqual(float(row[self.sim.trade.territory < 0].max(initial=0.0)), 0.0)
        self.assertTrue(e.knows(int(ids[0]), "foraging"))
        self.assertFalse(e.knows(10 ** 7, "foraging"))

    def test_the_arts_reach_conditions_and_routes(self):
        from histsim.sim.conditions import Conditions
        e = self.sim.economy
        cond = Conditions.usual(len(self.scenario.species), self.sim.world.size)
        cond.death += 0.1
        e.apply(self.sim.year, cond)
        farm = e.row_effect("farm", self.sim.trade.territory)
        order = np.ones(farm.size)                           # (a realm's order: manors, collectives; 1 without politics)
        terr = self.sim.trade.territory
        if e.politics is not None:
            ok = (terr >= 0) & (terr < e.known.shape[1])
            order[ok] = e.politics.place_effect("farm", e.known.shape[1])[terr[ok]]
        self.assertTrue(np.allclose(cond.farm_factor, (1.0 + E.FARM_GAIN * farm) * order))
        self.assertTrue((cond.death <= 0.1 + 1e-12).all())
        arts = self.sim.trade._arts(self.sim.trade.territory)
        self.assertTrue((arts <= 1.0).all() and (arts > 0.2).all())

    def test_realms_tell_their_own_firsts(self):
        log = self.sim.realms.annals.log
        for kind in ("discovery_realm", "institution"):
            recs = [r for r in log if r["kind"] == kind]
            if kind == "discovery_realm":
                self.assertTrue(recs)
            keys = [(r["realms"][0], r["figures"]["tech"]) for r in recs]
            self.assertEqual(len(keys), len(set(keys)), f"a realm told the same {kind} twice")
            for r in recs:
                self.assertIn(r["figures"]["tech"], K.TECH_BY_ID)
                self.assertIn(r["figures"]["how"], ("local", "trade", "spread", "inspired", "cascade"))
                self.assertEqual(len(r["settlements"]), 1)
                if kind == "institution":
                    self.assertIn(r["figures"]["tech"], E.INSTITUTIONS)
                self.assertIsInstance(E.DESCRIBE[kind](r, object()), str)     # (any teller: plain words without one)
        # no more records than realm and technology pairs the realms' towns know
        self.assertLessEqual(len([r for r in log if r["kind"] == "discovery_realm"]),
                             sum(int(v.sum()) for v in self.sim.economy.realm_known.values()))

    def test_ships_cut_the_open_sea_and_bring_harbours_wealth(self):
        e, t = self.sim.economy, self.sim.trade
        ids = self.sim.settlements.living_ids()
        cut = t._lane_arts(ids, ids[::-1])
        self.assertTrue(((cut > 0.2) & (cut <= 1.0)).all())
        sea = e.effect("sea")
        if (sea[ids] > 0).any():
            self.assertLess(float(cut.min()), 1.0)
        rows = self.sim.settlements.rows_of(ids)
        coast = self.sim.world.coast[rows]
        self.assertGreater(float(e.wealth[ids][coast].mean()), float(e.wealth[ids][~coast].mean()))

    def test_a_realm_without_the_economy_is_neutral(self):
        bare = dataclasses.replace(self.scenario, economy={"enabled": False, "rate": 1.0})
        sim = Simulation(bare, self.bundle, seed=1)
        sim.run(30)
        self.assertIsNone(sim.economy)
        self.assertTrue(np.all(sim.settlements.wealth == 0.5))


if __name__ == "__main__":
    unittest.main()
