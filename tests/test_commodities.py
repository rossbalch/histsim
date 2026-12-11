"""The provisional commodity tree: well formed, grounded in the world's data, and as rare as it says."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.scenario import ScenarioError
from histsim.bundle import Bundle
from histsim.sim import commodities as K
from histsim.sim.engine import Simulation

POC = scenario.ROOT / "scenarios" / "poc.toml"
NEEDS = {"t", "tmin", "rain", "soil", "elev", "rock", "ore", "coast", "water", "river", "flood", "wet", "pasture",
         "volcano", "magic", "slope"}


class Tree(unittest.TestCase):
    def test_every_entry_is_well_formed(self):
        ids = [c.id for c in K.TREE]
        self.assertEqual(len(ids), len(set(ids)))
        for c in K.TREE:
            self.assertIn(c.rarity, K.RARITIES, c.id)
            self.assertIn(c.value, range(1, 6), c.id)
            self.assertTrue(0 <= c.bulk <= 1 and 0 <= c.perishable <= 1, c.id)
            self.assertGreaterEqual(len(c.path.split("/")), 3, c.id)
            self.assertLessEqual(set(c.needs), NEEDS, c.id)

    def test_the_users_examples_stand_where_they_were_put(self):
        by = K.BY_ID
        self.assertEqual((by["saffron"].path.split("/")[:2], by["saffron"].rarity), (["Crops", "Spice"], "rare"))
        self.assertEqual(by["cotton"].rarity, "uncommon")
        self.assertEqual(by["flax"].rarity, "common")
        self.assertIn("Textile", by["flax"].path)
        self.assertEqual(by["potato"].rarity, "common")
        self.assertEqual(by["orange"].rarity, "uncommon")
        self.assertIn("saffron", [c.id for c in K.of_path("Crops/Spice")])

    def test_the_super_types_are_the_ones_chosen(self):
        self.assertEqual(K.supers(), ["Crops", "Animals", "Creatures", "Natural Resources", "Sea", "Minerals", "Magical"])
        self.assertEqual(K.of_path("Forest"), [])
        for creature in ("honey", "silk", "pearl", "truffle", "coral", "cochineal"):
            self.assertEqual(K.BY_ID[creature].super, "Creatures", creature)
        for resource in ("timber", "reed", "papyrus", "peat", "incense", "hotspring"):
            self.assertEqual(K.BY_ID[resource].super, "Natural Resources", resource)

    def test_magic_has_a_wide_list(self):
        magical = K.of_path("Magical")
        self.assertGreaterEqual(len(magical), 30)
        self.assertGreaterEqual(len({c.sub for c in magical}), 6)       # crystal, stone, metal, beast, herb, wood, water
        for c in magical:
            self.assertIn("magic", c.needs, c.id)

    def test_rarer_goods_are_dearer_on_the_whole(self):
        mean = {r: np.mean([c.value for c in K.TREE if c.rarity == r]) for r in K.RARITIES}
        self.assertLess(mean["common"], mean["uncommon"])
        self.assertLess(mean["uncommon"], mean["rare"])
        self.assertLess(mean["rare"], mean["precious"])


class OnTheWorlds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worlds = {}
        for name in ("poc", "second"):
            bundle = Bundle(scenario.ROOT / "worlds" / name)
            cls.worlds[name] = bundle, K.fields(bundle)
        poc = scenario.load(POC)
        sim = Simulation(poc, cls.worlds["poc"][0], seed=1)
        cls.magic = K.fields(cls.worlds["poc"][0], magic=sim.magic.strength)

    def test_names_in_the_needs_exist_in_the_bundles(self):
        for bundle, f in self.worlds.values():
            rocks, ores = bundle.manifest["legends"]["rock"], f["resource_names"]      # (the bundle's, and the land side's rows)
            for c in K.TREE:
                for rock in c.needs.get("rock", []):
                    self.assertIn(rock, rocks, c.id)
                if "ore" in c.needs:
                    self.assertIn(c.needs["ore"][0], ores, c.id)

    def test_goods_are_as_rare_as_they_are_called(self):
        """On the main world within the stated bounds; on the other world within a factor of two of them."""
        for c in K.TREE:
            lo, hi = K.SHARE_BOUNDS[c.rarity]
            f = self.magic if "magic" in c.needs else self.worlds["poc"][1]
            share = K.share(c, f)
            self.assertTrue(lo <= share < hi, f"{c.id} ({c.rarity}) has {share:.3f} on the main world")
            if "magic" not in c.needs:
                other = K.share(c, self.worlds["second"][1])
                self.assertTrue(lo / 2 <= other < hi * 2, f"{c.id} ({c.rarity}) has {other:.3f} on the second world")

    def test_every_good_exists_somewhere_on_the_main_world(self):
        for c in K.TREE:
            f = self.magic if "magic" in c.needs else self.worlds["poc"][1]
            self.assertGreater(K.share(c, f), 0.0005, f"{c.id} is all but absent")

    def test_conditions_move_with_the_land(self):
        f = self.worlds["poc"][1]
        cold, hot = f["t"] < -5, f["t"] > 24
        self.assertEqual(float(K.suitability(K.BY_ID["cacao"], f)[cold].max()), 0.0)
        self.assertEqual(float(K.suitability(K.BY_ID["reindeer"], f)[hot].max()), 0.0)


class Technology(unittest.TestCase):
    def test_the_ladder_is_sound(self):
        ids = [t.id for t in K.TECHS]
        self.assertEqual(len(ids), len(set(ids)))
        for t in K.TECHS:
            self.assertIn(t.age, range(len(K.AGES)), t.id)
            for need in t.requires:
                self.assertIn(need, K.TECH_BY_ID, f"{t.id} wants {need}")
                self.assertLessEqual(K.TECH_BY_ID[need].age, t.age, f"{t.id} comes before {need}")
            for o in t.opens:
                self.assertTrue(o in K.BY_ID or K.of_path(o), f"{t.id} opens {o}, which is nothing")
        # no cycles: every tech's closure is reached without meeting itself
        for t in K.TECHS:
            seen, todo = set(), list(t.requires)
            while todo:
                x = todo.pop()
                self.assertNotEqual(x, t.id, f"{t.id} rests on itself")
                if x not in seen:
                    seen.add(x)
                    todo.extend(K.TECH_BY_ID[x].requires)

    def test_each_tech_does_something(self):
        from histsim.sim import industry
        needed = {r for t in K.TECHS for r in t.requires} | {r.tech for r in industry.RECIPES} | {K.tech_of(c) for c in K.TREE}
        for t in K.TECHS:
            if t.id != "foraging":
                self.assertTrue(t.opens or t.fx or t.id in needed, f"{t.id} opens nothing, has no effect and nothing rests on it")

    def test_every_tech_has_a_path_from_foraging(self):
        known, todo = {"foraging"}, True
        while todo:
            todo = [t.id for t in K.TECHS if t.id not in known and set(t.requires) <= known]
            known.update(todo)
        self.assertEqual(known, set(K.TECH_BY_ID), "techs that can never be learned: " + ", ".join(sorted(set(K.TECH_BY_ID) - known)))

    def test_the_tree_is_a_real_tree(self):
        self.assertGreaterEqual(len(K.TECHS), 100)
        def d(i):
            return 1 + max((d(r) for r in K.TECH_BY_ID[i].requires), default=0)
        self.assertGreaterEqual(max(d(t.id) for t in K.TECHS), 8)             # depth
        self.assertGreaterEqual(sum(len(t.requires) >= 2 for t in K.TECHS), 40)   # cross-links
        for t in K.TECHS:
            self.assertEqual(len(set(t.requires)), len(t.requires), t.id)

    def test_the_names_other_parts_rely_on_exist(self):
        for name in ("writing", "mathematics", "philosophy", "code-of-law", "bureaucracy", "banking", "printing",
                     "scientific-method", "medicine", "sanitation", "crop-rotation", "heavy-plough", "watermill",
                     "selective-breeding", "wheel", "roads", "bridges", "harness", "navigation", "masonry", "engineering",
                     "fortification", "siege-engines", "standing-army", "diplomacy"):
            self.assertIn(name, K.TECH_BY_ID)
        by = K.TECH_BY_ID
        self.assertEqual(set(by["sanitation"].requires), {"wells", "aqueducts", "sewers"})
        self.assertLess(by["writing"].age, by["printing"].age)
        self.assertIn("papermaking", by["printing"].requires)
        self.assertIn("printing", by["scientific-method"].requires)

    def test_the_institutions_are_technologies(self):
        from histsim.sim import economy as E
        contract = {"customary-law", "code-of-law", "courts", "bureaucracy", "census", "taxation", "standing-army",
                    "civil-service", "guilds", "banking", "universities", "parliament", "constitution", "public-health",
                    "quarantine"}                                           # docs/archive/contracts-round5.md
        self.assertEqual(set(E.INSTITUTIONS), contract)
        by = K.TECH_BY_ID
        for i in contract:
            self.assertIn(i, by)
            self.assertTrue(by[i].fx, i)
        for i in ("public-health", "quarantine"):
            self.assertIn("health", by[i].fx)
        self.assertLess(by["customary-law"].age, by["code-of-law"].age)
        self.assertLess(by["courts"].age, by["parliament"].age)
        self.assertLess(by["parliament"].age, by["constitution"].age)
        self.assertIn("commerce", by["banking"].fx)
        self.assertIn("commerce", by["guilds"].fx)

    def test_effects_are_small_named_and_where_the_story_puts_them(self):
        for t in K.TECHS:
            for name, v in t.fx.items():
                self.assertIn(name, K.EFFECTS, t.id)
                self.assertTrue(0 < v <= 0.4, f"{t.id} {name} {v}")
        by = K.TECH_BY_ID
        self.assertGreater(by["heavy-plough"].fx["farm"], by["ard"].fx["farm"])
        self.assertGreater(by["germ-theory"].fx["health"], by["herbalism"].fx["health"])
        self.assertIn("admin", by["bureaucracy"].fx)
        self.assertIn("mobility", by["roads"].fx)
        self.assertIn("learning", by["writing"].fx)
        self.assertIn("defence", by["fortification"].fx)
        self.assertIn("arms", by["standing-army"].fx)
        for e in K.EFFECTS:
            self.assertTrue(any(e in t.fx for t in K.TECHS), e)

    def test_animals_give_goods_of_their_own(self):
        by = K.BY_ID
        for good in ("wool", "goathair", "camelhair", "alpacawool", "merino", "milk", "hides", "tallow", "bone", "feathers",
                     "down", "wax", "beaver", "fox", "sable", "ermine", "bear", "fur", "geese", "ducks", "rabbit",
                     "buffalo", "waterbuffalo", "llama", "mule"):
            self.assertIn(good, by)
        self.assertEqual(K.tech_of(by["wool"]), "herding")
        self.assertEqual(K.tech_of(by["merino"]), "selective-breeding")
        self.assertEqual(K.tech_of(by["wax"]), "beekeeping")
        self.assertEqual(K.tech_of(by["mule"]), "riding")
        self.assertEqual(K.tech_of(by["beaver"]), "foraging")          # pelts are hunted
        self.assertEqual(K.tech_of(by["hides"]), "foraging")
        self.assertGreaterEqual(len(K.of_path("Animals/Pelt")), 5)
        self.assertGreaterEqual(len(K.of_path("Animals/Fleece")), 4)
        self.assertIn("Animals/Herd/Small stock", {c.path for c in K.TREE})          # (scenario knacks use these prefixes)
        self.assertIn("Animals/Herd/Highland stock", {c.path for c in K.TREE})
        self.assertIn("Animals/Mount", {c.path.rsplit("/", 1)[0] for c in K.TREE})

    def test_every_good_has_a_tech_and_the_sensible_ones_come_late(self):
        for c in K.TREE:
            self.assertIn(K.tech_of(c), K.TECH_BY_ID, c.id)
        by = K.BY_ID
        self.assertEqual(K.tech_of(by["wheat"]), "farming")
        self.assertEqual(K.tech_of(by["game"]), "foraging")
        self.assertEqual(K.tech_of(by["silk"]), "silk-rearing")
        self.assertEqual(K.tech_of(by["tin"]), "smelting")
        self.assertEqual(K.tech_of(by["whale"]), "whaling")
        self.assertEqual(K.tech_of(by["dragonbone"]), "high-magic")
        self.assertLess(K.age_of(by["wheat"]), K.age_of(by["copper"]))
        self.assertLess(K.age_of(by["copper"]), K.age_of(by["iron"]))
        self.assertLess(K.age_of(by["iron"]), K.age_of(by["nickel"]))
        self.assertLess(K.age_of(by["nickel"]), K.age_of(by["aluminium"]))
        self.assertEqual(K.age_of(by["timber"]), 0)

    def test_a_good_needs_everything_its_tech_rests_on(self):
        iron = K.BY_ID["iron"]
        self.assertFalse(K.available(iron, ["iron-working"]))
        self.assertTrue(K.available(iron, ["delving", "pottery", "smelting", "bronze-working", "iron-working"]))
        self.assertTrue(K.available(K.BY_ID["fish"], []))
        self.assertFalse(K.available(K.BY_ID["wheat"], []))


class Species(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario = scenario.load(POC)
        cls.species = {s["id"]: s for s in cls.scenario.species}
        bundle = Bundle(scenario.ROOT / "worlds" / "poc")
        sim = Simulation(cls.scenario, bundle, seed=1)
        cls.f = K.fields(bundle, magic=sim.magic.strength)

    def test_traits_and_knacks_set_what_a_species_takes_to(self):
        human, highland, forest = (self.species[k] for k in ("human", "highland", "forest"))
        iron, spell, wood, yak = (K.BY_ID[k] for k in ("iron", "moonbloom", "timber", "yak"))
        self.assertGreater(K.aptitude(highland, iron), K.aptitude(human, iron))
        self.assertGreater(K.aptitude(forest, spell), K.aptitude(highland, spell))
        self.assertGreater(K.aptitude(forest, wood), 1.0)
        self.assertGreater(K.aptitude(highland, yak), K.aptitude(human, yak))
        self.assertAlmostEqual(K.aptitude({}, K.BY_ID["fish"]), 1.0)       # neutral work, no knack

    def test_a_knack_by_id_beats_one_by_path(self):
        row = {"knacks": {"Crops": 2.0, "wheat": 0.5}}
        self.assertEqual(K.knack(row, K.BY_ID["wheat"]), 0.5)
        self.assertEqual(K.knack(row, K.BY_ID["barley"]), 2.0)
        self.assertEqual(K.knack(row, K.BY_ID["iron"]), 1.0)

    def test_where_a_species_lives_shows_in_what_it_is_known_for(self):
        highland = [c for _, c in K.specialties(self.species["highland"], self.f, top=12)]
        forest = [c for _, c in K.specialties(self.species["forest"], self.f, top=12)]
        self.assertTrue(any(c.super == "Minerals" for c in highland), [c.id for c in highland])
        self.assertTrue(any(c.id in ("yak", "goat") for c in highland), [c.id for c in highland])
        self.assertTrue(any(c.super in ("Natural Resources", "Magical") for c in forest), [c.id for c in forest])

    def test_the_scenario_reads_and_checks_knacks(self):
        text = POC.read_text(encoding="utf-8")
        self.assertEqual(self.species["forest"]["knacks"]["Natural Resources/Wood"], 1.4)
        with tempfile.TemporaryDirectory() as folder:
            for bad, why in (('"Sea" = 1.2', '"Fish and chips" = 1.2'), ('"Sea" = 1.2', '"Sea" = 9')):
                path = Path(folder) / "bad.toml"
                path.write_text(text.replace(bad, why, 1), encoding="utf-8")
                with self.assertRaises(ScenarioError, msg=why):
                    scenario.load(path)


class Quality(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = Bundle(scenario.ROOT / "worlds" / "poc")
        cls.f = K.fields(cls.bundle)

    def test_quality_is_where_the_good_is_and_in_range(self):
        for c in K.TREE:
            if "magic" in c.needs:
                continue
            q, ok = K.quality(c, self.f), K.suitability(c, self.f) >= 0.5
            self.assertTrue(((q >= 0) & (q <= 1)).all(), c.id)
            self.assertEqual(float(q[~ok].max(initial=0.0)), 0.0, c.id)

    def test_grades_spread_and_a_richer_deposit_is_finer(self):
        pooled = []
        for c in K.TREE:
            ok = K.suitability(c, self.f) >= 0.5
            if "magic" not in c.needs and ok.sum() >= 20:
                pooled.append(K.grade(K.quality(c, self.f)[ok]))
        shares = np.bincount(np.concatenate(pooled), minlength=len(K.GRADES)) / sum(g.size for g in pooled)
        self.assertTrue((shares > 0.03).all(), shares)
        self.assertTrue((shares < 0.6).all(), shares)
        self.assertEqual(len(K.GRADE_PRICE), len(K.GRADES))
        self.assertEqual(sorted(K.GRADE_PRICE), list(K.GRADE_PRICE))
        iron = K.BY_ID["iron"]
        ok = K.suitability(iron, self.f) >= 0.5
        level = self.f["resource"][self.f["resource_names"].index("Iron")]
        q = K.quality(iron, self.f)
        poor, rich = ok & (level < 0.45), ok & (level >= 0.7)
        self.assertGreater(q[rich].mean(), q[poor].mean())

    def test_a_crop_does_best_in_the_middle_of_its_range(self):
        wheat = K.BY_ID["wheat"]
        centre = np.abs(self.f["t"] - 12.5) < 1.5
        edge = (self.f["t"] < 8.5) | (self.f["t"] > 16)
        q, ok = K.quality(wheat, self.f), K.suitability(wheat, self.f) >= 0.5
        self.assertGreater(q[ok & centre].mean(), q[ok & edge].mean())


if __name__ == "__main__":
    unittest.main()
