"""Politics: regimes, stances, treasuries, marriages and coups (sim/politics.py, docs/reference/politics-design.md)."""

import dataclasses
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from histsim import ensemble, scenario
from histsim.bundle import Bundle
from histsim.scenario import ScenarioError
from histsim.sim import commodities as K
from histsim.sim import politics as P
from histsim.sim.chronicle import Teller
from histsim.sim.engine import Simulation

POC = scenario.ROOT / "scenarios" / "poc.toml"


def _text() -> str:
    return POC.read_text(encoding="utf-8").replace("\r\n", "\n")


class Setup(unittest.TestCase):
    def test_the_scenarios_turn_it_on(self):
        for name in ("poc", "second", "third"):
            sc = scenario.load(scenario.ROOT / "scenarios" / f"{name}.toml")
            self.assertTrue(sc.politics["enabled"], name)
            self.assertEqual(sc.politics["rate"], 1.0)

    def test_it_is_off_unless_the_file_says(self):
        text = _text().replace("[politics]\nenabled = true", "[politics]\nenabled = false", 1)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "off.toml"
            path.write_text(text, encoding="utf-8")
            self.assertFalse(scenario.load(path).politics["enabled"])

    def test_politics_need_realms(self):
        text = _text().replace("[kingdoms]\nenabled = true", "[kingdoms]\nenabled = false", 1)
        self.assertNotEqual(text, _text())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.toml"
            path.write_text(text.replace("[characters]\nenabled = true", "[characters]\nenabled = false", 1), encoding="utf-8")
            with self.assertRaises(ScenarioError):
                scenario.load(path)

    def test_an_unknown_key_is_refused(self):
        text = _text().replace("[politics]\nenabled = true", "[politics]\nenabled = true\nfoo = 1", 1)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.toml"
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(ScenarioError):
                scenario.load(path)


class Tables(unittest.TestCase):
    def test_the_tables_are_consistent(self):
        self.assertEqual(P.check_tables(), [])
        self.assertIn("feudal", P.REGIMES)
        self.assertIn("neutral", P.STANCES)
        for want in ("feudal", "oligarchy", "merchant", "republic", "commune", "dictatorship"):
            self.assertIn(want, P.REGIMES)
        for want in ("expansionist", "isolationist", "colonialist", "city_state", "nomadic"):
            self.assertIn(want, P.STANCES)

    def test_every_technology_named_is_in_the_tree(self):
        for tech in sorted(P.tech_ids()):           # (an institution of the contract may not be in the tree yet: then unknown)
            if tech not in P.INSTITUTIONS:
                self.assertIn(tech, K.TECH_BY_ID, f"{tech} is not in the tree")
        self.assertFalse(hasattr(P, "TECH_FALLBACK"))

    def test_feudal_and_dictatorship_need_nothing(self):
        for name in ("feudal", "dictatorship", "tribal"):
            self.assertFalse(P.REGIMES[name]["need"].get("tech"), name)

    def test_modifiers_combine(self):
        m = P.mods_of("merchant", "expansionist")
        self.assertAlmostEqual(m["war"], P.REGIMES["merchant"]["mods"]["war"] * P.STANCES["expansionist"]["mods"]["war"])
        self.assertAlmostEqual(m["hire"], P.REGIMES["merchant"]["mods"]["hire"])
        self.assertEqual(P.mods_of(None, None), P.mods_of("", "neutral"))
        n = P.mods_of(None, None)
        self.assertTrue(all(n[k] == 1.0 for k in P.MULT) and all(n[k] == 0.0 for k in P.ADD))

    def test_needs(self):
        know = lambda have: (lambda t: t in have)
        f = lambda **kw: SimpleNamespace(**{"towns": 3, "wealth": 0.6, "farming": 0.3, "coast": True, "zeal": 0.3, "faith": -1, "grass": 0.0,
                                            "ambition": 0.5, "regime": "feudal", "know": know(set()), **kw})
        ok = P.Politics._ok
        self.assertTrue(ok(P.REGIMES["feudal"]["need"], f()))
        self.assertFalse(ok(P.REGIMES["oligarchy"]["need"], f()))               # no writing
        self.assertTrue(ok(P.REGIMES["oligarchy"]["need"], f(know=know({"writing", "papermaking"}))))
        self.assertFalse(ok(P.REGIMES["tribal"]["need"], f(towns=8)))            # too large to enter ...
        self.assertTrue(ok(P.REGIMES["tribal"]["need"], f(towns=8), staying=True))  # ... but may stay a while
        self.assertFalse(ok(P.STANCES["city_state"]["need"], f(towns=4)))
        self.assertTrue(ok(P.STANCES["city_state"]["need"], f(towns=4), staying=True))
        self.assertFalse(ok(P.STANCES["city_state"]["need"], f(wealth=0.3)))
        self.assertTrue(ok(P.STANCES["city_state"]["need"], f(wealth=0.3, regime="merchant")))
        self.assertFalse(ok(P.STANCES["nomadic"]["need"], f(farming=0.2)))       # no beasts to ride or herd
        self.assertTrue(ok(P.STANCES["nomadic"]["need"], f(farming=0.2, know=know({"herding"}))))
        self.assertFalse(ok(P.STANCES["nomadic"]["need"], f(farming=0.9, know=know({"herding"}))))
        self.assertTrue(ok(P.STANCES["nomadic"]["need"], f(farming=0.9, grass=0.4, know=know({"riding"}))))   # steppe
        self.assertFalse(ok(P.REGIMES["theocracy"]["need"], f(zeal=0.9)))        # no faith
        self.assertTrue(ok(P.REGIMES["theocracy"]["need"], f(zeal=0.9, faith=1)))
        self.assertFalse(ok(P.STANCES["colonialist"]["need"], f(coast=False, port=False, know=know({"seafaring", "shipbuilding"}))))
        self.assertTrue(ok(P.STANCES["colonialist"]["need"], f(coast=False, port=True, know=know({"seafaring", "shipbuilding"}))))


def _stub(realms, owner, year=100):
    """A Politics with just enough of a world round it to compute effects (no economy: the capital knows nothing)."""
    pol = P.Politics.__new__(P.Politics)
    pol.R = SimpleNamespace(economy=None, year=year, realm_list=realms, owner=np.array(owner, np.int32),
                            _at_war=lambda r: [])
    return pol


def _realm(i, regime, stance="neutral", **kw):
    return {"id": i, "regime": regime, "stance": stance, "ended": None, "capital": 0, "unrest": 0.0, "bankrupt": False,
            "broke_year": None, "wars": [], **kw}


class Development(unittest.TestCase):
    def test_the_table_keys_are_read(self):
        for key in ("learn", "trade", "border", "growth", "farm"):
            self.assertIn(key, P.MULT)
        self.assertIn("wealth", P.ADD)
        used = {k for table in (P.REGIMES, P.STANCES) for row in table.values() for k in row["mods"]}
        for key in ("learn", "trade", "border", "growth", "farm", "wealth"):
            self.assertIn(key, used)

    def test_neutral_without_a_realm_and_without_politics(self):
        pol = _stub([], [])
        for name in ("learn", "trade", "growth", "farm"):
            self.assertTrue(np.all(pol.place_effect(name, 5) == 1.0))
        self.assertTrue(np.all(pol.place_effect("wealth", 5) == 0.0))
        self.assertTrue(np.all(pol.hop_factor([0, 1], [1, 2]) == 1.0))
        # free towns stay neutral beside a realm's
        pol = _stub([_realm(0, "merchant")], [0, 0, -1, -1])
        self.assertTrue(np.all(pol.place_effect("learn", 6)[2:] == 1.0))
        self.assertGreater(pol.place_effect("learn", 6)[0], 1.0)
        self.assertEqual(pol.place_effect("wealth", 6)[5], 0.0)
        # a scenario with politics off wires nothing in
        sc = dataclasses.replace(scenario.load(POC), politics={"enabled": False, "rate": 1.0})
        sim = Simulation(sc, Bundle(scenario.ROOT / "worlds" / "poc"), seed=2)
        self.assertIsNone(sim.settlements.politics)
        self.assertIsNone(sim.economy.politics)

    def test_a_merchant_realms_towns_find_technology_faster_than_a_dictatorships(self):
        pol = _stub([_realm(0, "merchant"), _realm(1, "dictatorship"), _realm(2, "tribal")], [0, 1, 2])
        learn = pol.place_effect("learn", 3)
        self.assertGreater(learn[0], learn[1] * 1.2)             # a margin of 20 % or more
        self.assertGreater(learn[1], learn[2])
        self.assertTrue(np.all(np.abs(learn - 1.0) <= 0.25))     # modest: at most a quarter either way
        # in the discovery chance itself: the multiplier is on the boost, so the chance scales with it
        chance = lambda x: 1.0 - np.exp(-3e-3 * x)
        self.assertGreater(chance(learn[0]), chance(learn[1]))

    def test_trade_is_cheaper_inside_a_merchant_realm_and_dearer_across_an_isolationists_border(self):
        pol = _stub([_realm(0, "merchant"), _realm(1, "feudal", "isolationist"), _realm(2, "feudal")], [0, 0, 1, 2, -1])
        f = pol.hop_factor([0, 2, 3, 3], [1, 3, 4, 2])        # inside merchant; isolationist-to-other; other-to-free; across
        self.assertLess(f[0], 1.0)
        self.assertGreater(f[1], 1.0)
        self.assertEqual(f[2], 1.0)

    def test_growth_and_wealth_are_modest(self):
        for regime in P.REGIMES:
            for stance in P.STANCES:
                fx = _stub([], []).realm_effect(_realm(0, regime, stance), 100)
                self.assertTrue(0.88 <= fx["growth"] <= 1.1, (regime, stance, fx))
                self.assertTrue(abs(fx["wealth"]) <= 0.07, (regime, stance, fx))
                self.assertTrue(0.7 <= fx["learn"] <= 1.35, (regime, stance, fx))

    def test_bankruptcy_drag_decays(self):
        pol = _stub([], [])
        r = _realm(0, "feudal", broke_year=100)
        self.assertEqual(pol.drag(r, 100), 1.0 - 0.0)
        d = [pol.drag(r, 100 + k) for k in (0, 10, 20, 30, 60)]
        self.assertTrue(all(a >= b for a, b in zip(d, d[1:])))
        self.assertEqual(d[-1], 0.0)
        self.assertEqual(pol.drag(_realm(0, "feudal"), 100), 0.0)
        g = [pol.realm_effect(r, 100 + k)["growth"] for k in (0, 15, 30)]
        w = [pol.realm_effect(r, 100 + k)["wealth"] for k in (0, 15, 30)]
        self.assertLess(g[0], g[1])
        self.assertLess(g[1], g[2])
        self.assertLess(w[0], w[2])
        self.assertTrue(pol.drag({**r, "bankrupt": True}, 400) == 1.0)

    def test_unrest_and_heavy_tax_hold_growth_back(self):
        pol = _stub([], [])
        calm, riot = _realm(0, "feudal"), _realm(0, "feudal", unrest=0.9)
        self.assertLess(pol.realm_effect(riot, 100)["growth"], pol.realm_effect(calm, 100)["growth"])
        self.assertLess(pol.realm_effect(_realm(0, "merchant", "city_state"), 100)["growth"],
                        P.mods_of("merchant", "city_state")["growth"])


class WarMotives(unittest.TestCase):
    """A war's reason is a motive: `hire` only where hired swords tip a fight, `plunder` where thin coin meets a prize."""

    def _why(self, treasury, edge, rich=0.0, stance="neutral", rd_treasury=1.0):
        pol = _stub([], [])
        ra = _realm(0, "feudal", stance, treasury=treasury, income=1.0)
        rd = _realm(1, "feudal", treasury=rd_treasury, income=1.0)
        why = []
        pol.war_motives(ra, rd, 1.0, why, None, edge=edge, rich=rich)
        return why

    def test_hire_is_a_motive_only_when_the_swords_tip_the_fight(self):
        self.assertIn("hire", self._why(3.0, 1.0))                 # rich, level: hired swords put it ahead
        self.assertNotIn("hire", self._why(3.0, 0.5))              # swords would not make up so much
        self.assertNotIn("hire", self._why(3.0, 1.6))              # already the stronger: no need of them
        self.assertNotIn("hire", self._why(1.0, 1.0))              # no full treasury to hire with

    def test_plunder_is_sought_by_the_thin_and_the_raiders_from_a_prize(self):
        self.assertIn("plunder", self._why(0.2, 1.0, rich=0.2))
        self.assertNotIn("plunder", self._why(0.2, 1.0, rich=0.0))             # nothing worth taking
        self.assertNotIn("plunder", self._why(0.2, 3.0, rich=0.2))             # not a fight it can win
        self.assertNotIn("plunder", self._why(2.0, 1.0, rich=0.2))             # not thin
        self.assertIn("plunder", self._why(-0.5, 1.0))                         # in debt: whatever the neighbour
        self.assertIn("plunder", self._why(2.0, 1.0, rich=0.2, stance="nomadic"))
        self.assertIn("raid", self._why(2.0, 1.0, stance="nomadic"))


class Grudges(unittest.TestCase):
    def _chars(self):
        from histsim.sim import characters as C
        c = C.Characters.__new__(C.Characters)
        c.people, c.bonds, c.grudge = [], {}, {}
        c.realms = SimpleNamespace(realm_list=[{"ruler": None}, {"ruler": None}, {"ruler": None}])
        return C, c

    def test_a_quarrel_between_houses_outlives_their_rulers(self):
        C, c = self._chars()
        self.assertEqual(c.feud(0, 1), 0.0)
        c._grudge(0, 1, C.GRUDGE_WAR)                      # a war declared
        c._grudge(1, 0, C.GRUDGE_TAKEN)                    # a town taken
        self.assertLess(c.feud(0, 1), 0.0)
        self.assertEqual(c.feud(0, 1), c.feud(1, 0))
        self.assertEqual(c.feud(0, 2), 0.0)                # nobody else's business
        two_wars = c.feud(0, 1)
        c._grudge(0, 1, C.GRUDGE_WAR)
        c._grudge(0, 1, C.GRUDGE_TAKEN)
        self.assertLess(c.feud(0, 1), -0.6)                # a second such war: a feud (realms.FEUD)
        # a peace and a marriage soothe it; the years fade it
        c._grudge(0, 1, 0.0, C.GRUDGE_PEACE)
        self.assertGreater(c.feud(0, 1), two_wars * 2)
        for _ in range(200):
            c._cool()
        self.assertEqual(c.feud(0, 1), 0.0)
        self.assertEqual(c.grudge, {})

    def test_a_grudge_is_saved(self):
        C, c = self._chars()
        c._grudge(0, 2, 0.5)
        state = {"people": [], "bonds": {}, "cursor": 0, "hero_power": {}, "patron": {}, "healers": {}, "year": 0, "grudge": dict(c.grudge)}
        d = C.Characters.__new__(C.Characters)
        d.load(state)
        self.assertEqual(d.grudge, c.grudge)


class Institutions(unittest.TestCase):
    def test_institutions_change_the_modifiers(self):
        bare, law = P.mods_of("republic", "neutral"), P.mods_of("republic", "neutral", ("parliament", "constitution"))
        self.assertLess(law["coup"], bare["coup"])                     # an assembly and a charter: fewer coups ...
        self.assertLess(law["crisis"], bare["crisis"])                 # ... and fewer contested elections
        m = P.mods_of("merchant", "neutral", ("guilds",))
        self.assertGreater(m["wealth"], P.mods_of("merchant", "neutral")["wealth"])
        self.assertGreater(P.mods_of("feudal", "neutral", ("universities",))["learn"], P.mods_of("feudal", "neutral")["learn"])
        self.assertEqual(P.mods_of("feudal", "neutral", ()), P.mods_of("feudal", "neutral"))
        for t in P.INSTITUTION_MODS:
            self.assertIn(t, P.INSTITUTIONS)

    def test_institutions_open_and_weight_regimes(self):
        know = lambda have: (lambda t: t in have)
        f = lambda **kw: SimpleNamespace(**{"towns": 3, "wealth": 0.6, "farming": 0.3, "coast": True, "zeal": 0.3, "faith": -1,
                                            "grass": 0.0, "ambition": 0.5, "regime": "feudal", "unity": 0.0, "span": 1.0,
                                            "unrest": 0.0, "warlike": 1.0, "wins": 0, "setback": 0.0, "know": know(set()), **kw})
        need = P.REGIMES["republic"]["need"]
        self.assertFalse(P.Politics._ok(need, f(know=know({"writing", "code-of-law"}))))
        self.assertTrue(P.Politics._ok(need, f(know=know({"writing", "code-of-law", "parliament"}))))      # a parliament, or
        self.assertTrue(P.Politics._ok(need, f(know=know({"writing", "code-of-law", "philosophy"}))))     # the old way
        w = lambda have, regime: P.Politics._weight(P.REGIMES[regime], f(know=know(have)), "rose")
        self.assertGreater(w({"writing", "code-of-law", "parliament"}, "republic"), w({"writing", "code-of-law", "philosophy"}, "republic"))
        self.assertGreater(w({"guilds"}, "merchant"), w(set(), "merchant"))
        self.assertLess(w({"constitution"}, "feudal"), w(set(), "feudal"))

    def test_bureaucratic_collection(self):
        pol = _stub([_realm(0, "feudal")], [0])
        base = pol.collection(pol.R.realm_list[0])
        pol.know = lambda place, t: t in ("census", "taxation", "civil-service")
        self.assertGreater(pol.collection(pol.R.realm_list[0]), base)

    def test_heir_traits_are_traits(self):
        from histsim.sim import characters as C
        from histsim.sim import realms as RM
        every = {t for line in C.LINES for t in line}
        for t in RM.HEIR_TRAITS:
            self.assertIn(t, every)
        self.assertIn("heir", C.WORKS_TEXT)
        for calling in C.CALLINGS:
            self.assertIn(calling, C.SKILL_AREA)


class OnARun(unittest.TestCase):
    YEARS = 2500

    @classmethod
    def setUpClass(cls):
        cls.scenario = scenario.load(POC)
        cls.bundle = Bundle(scenario.ROOT / "worlds" / "poc")
        cls.sim = Simulation(cls.scenario, cls.bundle, seed=1)
        cls.sim.run(cls.YEARS - 5)
        cls.before = {r["id"]: float(r["treasury"]) for r in cls.sim.realms.realm_list if r["ended"] is None}
        cls.sim.run(5)
        cls.R = cls.sim.realms

    def test_realms_have_valid_regime_and_stance(self):
        self.assertGreater(len(self.R.realm_list), 3)
        for realm in self.R.realm_list:
            self.assertIn(realm["regime"], P.REGIMES)
            self.assertIn(realm["stance"], P.STANCES)
            self.assertEqual(realm["regime_log"][-1][1], realm["regime"])
            self.assertEqual(realm["stance_log"][-1][1], realm["stance"])
            self.assertTrue(realm["treasury"] == realm["treasury"])           # not nan
        pub = self.R.realms()
        self.assertTrue(pub)
        for x in pub:
            self.assertIn(x["regime"], P.REGIMES)
            self.assertIn("ruler_title", x)
            self.assertIn("treasury_years", x)

    def test_the_realm_detail_tells_the_accounts(self):
        living = [r for r in self.R.realm_list if r["ended"] is None]
        d = self.R.realm(living[0]["id"])
        for key in ("regime", "stance", "treasury", "income_year", "income_turn", "expenses_turn", "flows", "debt_limit"):
            self.assertIn(key, d)
        dev = d["development"]
        self.assertIn("mean_wealth", dev)
        self.assertGreater(dev["techs_at_capital"], 0)
        self.assertEqual(set(dev["effects"]), {"learn", "trade", "border", "growth", "farm", "wealth"})

    def test_the_realms_order_reaches_its_towns_and_not_the_free_ones(self):
        pol = self.R.politics
        n = len(self.sim.settlements.row)
        for name, neutral in (("learn", 1.0), ("trade", 1.0), ("growth", 1.0), ("farm", 1.0), ("wealth", 0.0)):
            eff = pol.place_effect(name, n)
            self.assertEqual(eff.shape, (n,))
            free = self.R.owner[:n] < 0
            self.assertTrue(np.all(eff[:self.R.owner.size][free[:eff.size]] == neutral))
        learn = pol.place_effect("learn", n)
        owned = np.flatnonzero(self.R.owner[:n] >= 0)
        # (regime x stance x universities reaches 1.2 x 1.1 x 1.06 = 1.4; round 6's faster spreading brings universities
        # to more capitals, so the bound is the tables' own, not 0.3)
        self.assertTrue(owned.size and np.all(np.abs(learn[owned] - 1.0) <= 0.45))
        self.assertTrue(learn[owned].std() > 0)                 # the orders differ

    def test_the_treasury_is_the_sum_of_its_flows(self):
        for realm in self.R.realm_list:
            self.assertAlmostEqual(realm["treasury"], sum(realm["flows"].values()), delta=1e-6 * max(1.0, abs(realm["treasury"])))

    def test_income_less_expenses_is_the_change_over_a_turn(self):
        checked = 0
        for realm in self.R.realm_list:
            if realm["id"] in self.before and realm["ended"] is None and realm["id"] in self.before:
                change = realm["treasury"] - self.before[realm["id"]]
                net = realm["last"]["income"] - realm["last"]["expenses"]
                self.assertAlmostEqual(change, net, delta=1e-6 * max(1.0, abs(change), abs(net)), msg=realm["name"])
                checked += 1
        self.assertGreater(checked, 0)

    def test_income_is_taxes_and_there_are_costs(self):
        living = [r for r in self.R.realm_list if r["ended"] is None]
        self.assertTrue(any(r["flows"].get("taxes", 0) > 0 for r in living))
        self.assertTrue(any(r["flows"].get("upkeep", 0) < 0 for r in living))

    def test_regime_changes_respect_the_technology_gates(self):
        audit = self.R.politics.audit
        for year, realm, regime, how, ok in audit:
            self.assertTrue(ok, f"{regime} chosen in {year} (realm {realm}, {how}) without its technologies")
        for a in self.R.annals.log:
            if a["kind"] == "regime_changed":
                self.assertIn(a["figures"]["to"], P.REGIMES)
                self.assertNotEqual(a["figures"]["from"], a["figures"]["to"])
                self.assertIn(a["figures"]["how"], ("reform", "revolution", "coup", "conquest", "forced"))

    def test_feudal_comes_first_and_the_mix_is_not_one_kind(self):
        first = {}
        for realm in self.R.realm_list:
            first.setdefault(realm["regime_log"][0][1], 0)
            first[realm["regime_log"][0][1]] += 1
        self.assertTrue({"tribal", "feudal"} & set(first))
        self.assertGreaterEqual(len(first), 2, first)

    def test_marriages_and_coups_are_coherent(self):
        log = self.R.annals.log
        for a in log:
            if a["kind"] == "marriage":
                self.assertEqual(len(a["realms"]), 2)
                self.assertEqual(len(a["figures"]["houses"]), 2)
            if a["kind"] == "coup":
                nxt = log[a["id"] + 1:a["id"] + 4]
                self.assertTrue(any(x["kind"] == "ruler_died" and x["figures"]["how"] == "overthrown" for x in nxt))
                self.assertTrue(any(x["kind"] == "crowned" and x["figures"]["how"] == "coup" for x in nxt))

    def test_every_new_record_reads_as_a_sentence(self):
        teller = self.R.teller()
        new = ("regime_changed", "stance_changed", "bankruptcy", "tribute", "marriage", "coup", "defection", "ruler_left", "hired")
        seen = set()
        for a in self.R.annals.log:
            if a["kind"] in new or (a["kind"] == "crowned" and a["figures"].get("how") in ("elected", "strongest", "claim", "coup")):
                text = teller.sentence(a)
                self.assertTrue(isinstance(text, str) and len(text) > 10, a)
                seen.add(a["kind"])
        self.assertIn("regime_changed", seen)

    def test_replay_from_a_keyframe_is_identical(self):
        other = self.sim.fork(self.YEARS - 500)
        other.run(500)
        self.assertEqual(other.digest(), self.sim.digest())

    def test_a_marriage_keeps_the_peace_and_gives_a_claim(self):
        other = self.sim.fork(self.sim.year)
        R, C = other.realms, other.characters
        living = [r for r in R.realm_list if r["ended"] is None and r["ruler"] is not None]
        self.assertGreaterEqual(len(living), 2)
        a, b = living[0]["id"], living[1]["id"]
        for realm in (R.realm_list[a], R.realm_list[b]):
            realm["kin"] = []
        C._marry(other.year, a, b, "peace", -1)
        self.assertTrue(R.politics.married(a, b, other.year))
        self.assertFalse(R.politics.married(a, b, other.year + P.MARRIAGE_YEARS + 1))
        self.assertEqual(R.realm_list[a]["kin"][0]["realm"], b)
        self.assertEqual(R.annals.log[-1]["kind"], "marriage")
        self.assertTrue(R.politics.claimant(R.realm_list[a], other.year))
        self.assertIsNone(R.politics.claimant(R.realm_list[a], other.year + P.CLAIM_YEARS + 1))
        C._marry(other.year, a, b, "peace", -1)                               # not twice
        self.assertEqual(sum(1 for x in R.annals.log if x["kind"] == "marriage"), 1 + sum(
            1 for x in self.R.annals.log if x["kind"] == "marriage"))

    def test_a_coup_puts_the_character_on_the_throne(self):
        other = self.sim.fork(self.sim.year)
        R = other.realms
        realm = next(r for r in R.realm_list if r["ended"] is None and r["ruler"] is not None)
        old = realm["ruler"]
        person = {"name": "Testa", "meaning": "test", "calling": "hero", "born": other.year - 35, "death_age": 80.0,
                  "attrs": {"might": 9, "cunning": 5, "ambition": 9, "mercy": 3, "zeal": 4, "curiosity": 5, "charm": 6, "wisdom": 7}}
        new = R.coup_by(other.year, realm["id"], person, other.peoples)
        self.assertIsNotNone(new)
        self.assertNotEqual(new, old)
        ruler = R.ruler_list[new]
        self.assertEqual(ruler["name"], "Testa")
        self.assertEqual(ruler["how"], "coup")
        self.assertEqual(R.ruler_list[old]["end"], "overthrown")
        self.assertEqual(realm["ruler"], new)
        kinds = [x["kind"] for x in R.annals.log[-6:]]
        self.assertIn("coup", kinds)
        text = R.teller().sentence(next(x for x in reversed(R.annals.log) if x["kind"] == "coup"))
        self.assertIn("Testa", text)

    def test_a_town_can_defect(self):
        other = self.sim.fork(self.sim.year)
        R = other.realms
        pair = None
        for a in R.realm_list:
            if a["ended"] is not None or len(R._members(a["id"])) < 2:
                continue
            for b in R.realm_list:
                if b["id"] != a["id"] and b["ended"] is None:
                    pair = (a, b)
                    break
            if pair:
                break
        self.assertIsNotNone(pair)
        a, b = pair
        town = next(int(i) for i in R._members(a["id"]) if int(i) != a["capital"])
        person = {"name": "Turn", "calling": "hero"}
        aid = R.defect(other.year, a["id"], town, b["id"], person)
        self.assertIsNotNone(aid)
        self.assertEqual(int(R.owner[town]), b["id"])
        self.assertEqual(R.annals.log[aid]["kind"], "defection")
        self.assertIsNone(R.defect(other.year, a["id"], a["capital"], b["id"], person))     # never the capital

    def test_a_ruler_serves_a_term_in_a_chosen_regime(self):
        other = self.sim.fork(self.sim.year)
        R = other.realms
        realm = next(r for r in R.realm_list if r["ended"] is None and r["ruler"] is not None)
        realm["regime"] = "republic"
        old = realm["ruler"]
        R.term_ends(other.year, realm["id"], "term")
        self.assertNotEqual(realm["ruler"], old)
        self.assertEqual(R.ruler_list[realm["ruler"]]["how"] in ("elected", "claim"), True)
        self.assertIsNone(R.ruler_list[old]["died"])                            # alive, out of office
        self.assertEqual(R.ruler_list[old]["end"], "term ended")

    def test_bankruptcy_thins_the_levy_and_a_full_treasury_hires(self):
        R = self.R
        realm = next(r for r in R.realm_list if r["ended"] is None)
        self.assertEqual(R.politics.levy_factor({**realm, "bankrupt": True}), P.BROKE_MIGHT)
        self.assertEqual(R.politics.levy_factor({**realm, "bankrupt": False}), 1.0)
        self.assertEqual(R.politics.hired_factor({**realm, "hired": 100}, 100), 1.0 + P.HIRE_MIGHT)
        self.assertEqual(R.politics.hired_factor({**realm, "hired": 100}, 200), 1.0)

    def _ctx(self, other):
        R = other.realms
        ctx = R._context(other.year, other.peoples, other.comm, other.settlements, other.trade, other.events, other.magic)
        R._land_of(ctx)
        return ctx

    def test_a_claim_by_marriage_makes_a_personal_union(self):
        other = self.sim.fork(self.sim.year)
        R = other.realms
        living = [r for r in R.realm_list if r["ended"] is None and r["ruler"] is not None and r.get("union") is None
                  and len(R._members(r["id"]))]
        a, b = living[0], living[1]
        head = a["ruler"]
        claim = {"realm": a["id"], "house": R.ruler_list[head]["house"], "year": other.year, "ruler": head}
        self.assertEqual(R._union_head(b["id"], claim), head)
        old = b["ruler"]
        b["ruler"] = None
        nid = R._unite(other.year, b["id"], head, claim, -1, old, None)
        self.assertEqual(b["ruler"], nid)
        self.assertEqual(R.ruler_list[nid]["name"], R.ruler_list[head]["name"])
        self.assertEqual(R.ruler_list[nid]["born"], R.ruler_list[head]["born"])
        self.assertEqual(R._partner(a["id"]), b["id"])
        self.assertEqual(R._partner(b["id"]), a["id"])
        rec = R.annals.log[-1]
        self.assertEqual((rec["kind"], rec["figures"]["how"]), ("personal_union", "formed"))
        self.assertIn("one ruler", R.teller().sentence(rec))
        self.assertFalse(R._warring(a["id"], b["id"]))
        ctx = self._ctx(other)
        row = int(other.settlements.row[b["capital"]])
        self.assertGreater(R._might(b["id"], row, ctx), R._might(b["id"], row, ctx, alone=True))     # the other crown's share
        self.assertEqual(R._war_hazard(a["id"], b["id"], [(a["capital"], b["capital"])], ctx, 0)[0], 0.0)
        # the shared ruler dies: the realms merge or part, and the union is over
        R._ruler_dies(other.year, a["id"], "natural", ctx)
        self.assertIsNone(a.get("union"))
        self.assertIsNone(b.get("union"))
        last = [x for x in R.annals.log if x["kind"] == "personal_union"][-1]
        self.assertIn(last["figures"]["how"], ("merged", "parted"))
        self.assertTrue(isinstance(R.teller().sentence(last), str))
        if last["figures"]["how"] == "merged":
            self.assertEqual(b["ended"], other.year)
            self.assertEqual(len(R._members(b["id"])), 0)
        else:
            self.assertIsNotNone(b["ruler"])
            self.assertNotEqual(b["ruler"], nid)
        self.assertIsNotNone(a["ruler"])
        self.assertNotEqual(a["ruler"], head)

    def test_a_named_heir_is_a_character_and_takes_the_throne(self):
        from histsim.sim import characters as C
        other = self.sim.fork(self.sim.year)
        R, CH = other.realms, other.characters
        named = [x for x in self.R.annals.log if x["kind"] == "heir_named"]
        self.assertTrue(named)
        self.assertIn("heir", R.teller().sentence(named[-1]))
        keep = C.HEIR_NAME
        C.HEIR_NAME = 1.0
        try:
            CH._heirs(other.year + 5)
        finally:
            C.HEIR_NAME = keep
        realm = next(r for r in R.realm_list if r["ended"] is None and r["ruler"] is not None
                     and CH.named_heir(r["id"], other.year + 5) is not None and r.get("union") is None)
        heir = CH.named_heir(realm["id"], other.year + 5)
        self.assertEqual(heir["calling"], "heir")
        self.assertEqual(heir["house"], R.ruler_list[realm["ruler"]]["house"])
        R._ruler_dies(other.year + 5, realm["id"], "natural", None)
        new = R.ruler_list[realm["ruler"]]
        if new["how"] in ("heir", "child"):                                       # (else contested, and a claimant won)
            self.assertEqual(new["name"], heir["name"])
            self.assertEqual(heir["calling"], "ruler")
            self.assertEqual(heir["ruler"], new["id"])
            self.assertIsNone(heir["heir_of"])

    def test_colonies_are_founded_over_the_water(self):
        from histsim.sim import realms as RM
        other = self.sim.fork(self.sim.year)
        R, S = other.realms, other.settlements
        calls = []

        def found_at(row, year, species, people, why="colony"):     # a stand-in for settlements.found_at (builder E)
            calls.append((row, why))
            if S.at_row[row] >= 0:
                return None
            S._settle(row, year, people, other.peoples.pop)
            return int(S.at_row[row])

        S.found_at = found_at
        ctx = self._ctx(other)
        keep = RM.COLONY, RM.COLONY_KM
        RM.COLONY, RM.COLONY_KM = 1.0, (100.0, 3000.0)
        try:
            for realm in R.realm_list:
                if realm["ended"] is None:
                    realm["stance"], realm["treasury"], realm["bankrupt"] = "colonialist", 10 * max(realm["income"], 1.0), False
            n = len(S.row)
            R._colonies(other.year, ctx)
        finally:
            RM.COLONY, RM.COLONY_KM = keep
        got = [x for x in R.annals.log if x["kind"] == "colony_founded"]
        self.assertTrue(got)
        rec = got[-1]
        j, port = rec["settlements"]
        self.assertGreaterEqual(j, 0)
        self.assertEqual(int(R.owner[j]), rec["realms"][0])
        self.assertTrue(other.world.coast[S.row[j]])
        self.assertNotEqual(R._landmass()[S.row[j]], R._landmass()[S.row[port]])        # across the water
        self.assertIn("colony", R.teller().sentence(rec))
        self.assertTrue(all(why == "colony" for _, why in calls))
        del S.found_at
        other.run(10)                                                    # the history goes on with the new town

    def test_skill_grows_by_practice(self):
        C = self.sim.characters
        skilled = [c for c in C.people if c.get("skill")]
        self.assertTrue(skilled)
        self.assertTrue(all(0.0 <= v <= 1.0 for c in skilled for v in c["skill"].values()))
        rulers = [r for r in self.R.ruler_list if r.get("skill", {}).get("rule", 0) > 0]
        self.assertTrue(rulers)
        c = next(c for c in C.people if c["calling"] == "scientist")
        raw = C._force({**c, "skill": {}})
        self.assertGreater(C._force({**c, "skill": {"learning": 1.0}}), raw)
        from histsim.sim.realms import skilled as sk
        r = self.R.ruler_list[0]
        self.assertGreaterEqual(sk({**r, "skill": {"rule": 1.0, "war": 1.0}}, "ability"), r["traits"]["ability"])
        self.assertLessEqual(sk({**r, "skill": {"rule": 1.0, "war": 1.0}}, "martial"), 1.0)

    def test_the_ensemble_counts_politics(self):
        row = ensemble.measure(self.sim)
        for key in ("realms: regime feudal", "realms: stance neutral", "realms: treasury at or below zero (share)",
                    "regime changes", "coups", "marriages", "bankruptcies", "wars: plunder", "wars: hire", "wars: raid"):
            self.assertIn(key, row)
        self.assertEqual(sum(v for k, v in row.items() if k.startswith("realms: regime ")), row["realms standing"])
        self.assertEqual(sum(v for k, v in row.items() if k.startswith("realms: stance ")), row["realms standing"])


class Neutral(unittest.TestCase):
    def test_politics_off_leaves_the_history_as_it_was(self):
        sc = scenario.load(POC)
        bundle = Bundle(scenario.ROOT / "worlds" / "poc")
        left_out = dataclasses.replace(sc, politics=None)
        switched = dataclasses.replace(sc, politics={"enabled": False, "rate": 1.0})
        a = Simulation(left_out, bundle, seed=3)
        b = Simulation(switched, bundle, seed=3)
        a.run(60)
        b.run(60)
        self.assertEqual(a.digest(), b.digest())
        self.assertIsNone(a.realms.politics)
        self.assertIsNone(b.realms.politics)


if __name__ == "__main__":
    unittest.main()
