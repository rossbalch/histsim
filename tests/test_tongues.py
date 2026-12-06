"""Tongues checks on the tiny made-up world, with a stand-in population that keeps the comm contract."""

import hashlib
import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.scenario import ScenarioError
from histsim.sim import rng
from histsim.sim import tongues_sounds as P
from histsim.sim.tongues import SOUNDS, Tongues
from histsim.sim.tongues_words import TRADE_WORDS
from histsim.sim import treecheck
from histsim.sim.world import World
from tests import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"
OLD_SOUNDS = ["p t k b d g m n s h l r w j a e i o u", "k g q t d kh gh m n r z v a o u",
              "f th s sh h l ll m n r w j a e i ae"]      # poc's species before they had foundations


def invented(sc):
    """The scenario with its species' foundations taken away: languages invented from the species' own sounds."""
    return replace(sc, species=[dict(sp, foundations=[], sounds=OLD_SOUNDS[i % 3].split())
                                for i, sp in enumerate(sc.species)])


class StandIn:
    """People spread to empty neighbouring cells, settlers taking their senders' community; a few cells die out."""

    def __init__(self, world: World, species: int, seed: int):
        self.world, self.S, self.seed = world, species, seed
        self.pop = np.zeros((species, world.size))

    def found(self):
        groups = []
        for s in range(self.S):
            for k in range(2):
                row = (s * 37 + k * self.world.size // 2) % self.world.size
                groups.append((s, np.array([row])))
                self.pop[s, row] = 100.0
        return groups

    def step(self, year, comm):
        w = self.world
        for s in range(self.S):
            cs = comm[s]
            go = (cs[w.edge_src] >= 0) & (cs[w.edge_dst] < 0)
            go &= rng.uniform(self.seed, "test/settle", year, np.arange(go.size), s) < 0.08
            for e in np.flatnonzero(go):
                if cs[w.edge_dst[e]] < 0:
                    cs[w.edge_dst[e]] = cs[w.edge_src[e]]
            die = (cs >= 0) & (rng.uniform(self.seed, "test/die", year, np.arange(w.size), s) < 0.004)
            cs[die] = -1
            self.pop[s] = np.where(cs >= 0, 100.0 + (np.arange(w.size) % 7) * 30, 0.0)


def run(world, sc, seed, years, start=None, contacts=None):
    people = StandIn(world, len(sc.species), seed)
    tongues = Tongues(world, sc, seed)
    comm = np.full((len(sc.species), world.size), -1, np.int32)
    tongues.found(people.found(), comm)
    for year in range(1, years + 1):
        people.step(year, comm)
        inhabited = comm >= 0
        if contacts is not None:
            given = contacts(year, tongues)
            if given is not None:
                tongues.set_contacts(given)
        tongues.step(year, people.pop, comm)
        assert np.array_equal(inhabited, comm >= 0), "tongues changed where people live"
    return people, tongues, comm


def digest(tongues, comm):
    h = hashlib.sha256(np.ascontiguousarray(comm).tobytes())
    for language in tongues.tree():
        h.update(repr(language).encode())
    for language in tongues.languages():
        h.update(repr(tongues.words(language["id"])).encode())
    h.update(repr(tongues.n_form).encode())
    return h.hexdigest()


class TongueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.world = World(Bundle(fixture.make(Path(cls.temp.name) / "world")))
        cls.sc = scenario.load(POC)
        cls.years = 400
        cls.people, cls.tongues, cls.comm = run(cls.world, cls.sc, 3, cls.years)

    @classmethod
    def tearDownClass(cls):
        cls.world = None
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def test_scenario_sounds_are_known(self):
        for path in (scenario.ROOT / "scenarios").glob("*.toml"):
            for sp in scenario.load(path).species:
                self.assertEqual([t for t in sp["sounds"] if t not in SOUNDS], [], path.name)

    def test_unknown_sound_is_a_scenario_error(self):
        species = [dict(self.sc.species[0], sounds=["p", "t", "k", "a", "i", "zz9"])]
        with self.assertRaises(ScenarioError):
            Tongues(self.world, replace(self.sc, species=species), 1)

    def test_change_is_regular_and_blocked_only_where_unpronounceable(self):
        enc = lambda *words: "#" + "#".join(P.encode(w.split()) for w in words) + "#"
        voicing = {"k": "sub", "map": [[SOUNDS["p"], SOUNDS["b"]], [SOUNDS["t"], SOUNDS["d"]]],
                   "L": [P.VOWELS], "R": [P.VOWELS]}
        out = P.apply(P.compile_rule(voicing), enc("a p a t a", "p a t", "o t u p"))
        self.assertEqual(out, enc("a b a d a", "p a t", "o d u p"))
        loss = {"k": "sub", "map": [[SOUNDS["a"], -1]], "L": [], "R": []}
        out = P.apply(P.compile_rule(loss), enc("t a k a", "k a", "a s t a m"))
        self.assertEqual(out, enc("t a k a", "k a", "a s t a m"))     # every word would lose its last vowel
        self.assertEqual(P.describe(voicing), "p t > b d / V_V")

    def test_people_and_communities(self):
        t, comm = self.tongues, self.comm
        language = t.language_of()
        self.assertEqual(language.shape, (len(t.c_species),))
        self.assertTrue((language[comm[comm >= 0]] >= 0).all())
        for s in range(comm.shape[0]):
            self.assertTrue(all(t.c_species[c] == s for c in np.unique(comm[s][comm[s] >= 0])))
        self.assertGreater(len(t.lex), 6, "communities should split as people spread")

    def test_languages_and_tree(self):
        t = self.tongues
        living = t.languages()
        self.assertTrue(living)
        tree = {x["id"]: x for x in t.tree()}
        for x in living:
            self.assertEqual(set(x), {"id", "name", "species", "speakers", "family", "communities", "since"})
            self.assertIsNone(tree[x["id"]]["died"])
            self.assertGreater(x["communities"], 0)
        for x in tree.values():
            if x["parent"] is not None:
                self.assertLessEqual(tree[x["parent"]]["born"], x["born"])
            self.assertTrue(t.words(x["id"], ["water"])[0])
        self.assertEqual(len({x["name"] for x in tree.values()}), len(tree), "names are unique")

    def test_words_stay_pronounceable_and_readable(self):
        t = self.tongues
        for c, lex in t.lex.items():
            words = lex[1:-1].split("#")
            self.assertEqual(len(words), t.M)
            self.assertTrue(all(P.ok(w) for w in words), c)
            self.assertLess(1 - len(set(words)) / t.M, 0.15, "too many homophones")
        for x in t.languages():
            for w in t.words(x["id"]):
                self.assertRegex(w, re.compile(r"^[a-zäöüæßéèāēōū']+$"))
        with self.assertRaises(ValueError):
            t.words(0, ["no such meaning"])

    def test_unrelated_founders_share_nothing_at_first(self):
        sc = replace(self.sc, languages={"origin": "per_founder", "change_rate": 1.0})
        people = StandIn(self.world, len(sc.species), 5)
        t = Tongues(self.world, sc, 5)
        comm = np.full((len(sc.species), self.world.size), -1, np.int32)
        t.found(people.found(), comm)
        ids = [x["id"] for x in t.languages()]
        self.assertEqual(len(ids), 2 * len(sc.species))
        self.assertEqual(len({t.family(i) for i in ids}), len(ids))
        self.assertEqual(t.compare(ids[0], ids[1])["shared"], 0.0)
        self.assertEqual(t.compare(ids[0], ids[0]), {"shared": 1.0, "borrowed": 0.0, "intelligibility": 1.0})

        # a loan is not shared ancestry ...
        a, b = t.l_anchor[ids[0]], t.l_anchor[ids[2]]           # two species, two families
        m = t._at["water"]
        words = t.lex[a][1:-1].split("#")
        words[m] = t.lex[b][1:-1].split("#")[m]
        t.lex[a] = "#" + "#".join(words) + "#"
        t.roots[a][m], t.loan[a][m] = t.roots[b][m], t.next_loan
        t.next_loan += 1
        loaned = t.compare(ids[0], ids[2])
        self.assertEqual((loaned["shared"], loaned["borrowed"]), (0.0, round(1 / t.M, 3)))
        self.assertGreater(loaned["intelligibility"], 0.0)       # ... though the borrowed word is understood
        # ... but a loan taken before a split is inherited by both daughters
        child = t._child(a, 1)
        daughter = t._new_language(ids[0], 1, t.c_species[a], child, t.lex[child])
        self.assertEqual(t.compare(ids[0], daughter)["shared"], 1.0)
        self.assertEqual(t.compare(daughter, ids[2])["borrowed"], round(1 / t.M, 3))

    def test_one_origin_makes_one_family(self):
        sc = replace(invented(self.sc), languages={"origin": "one", "change_rate": 1.0})
        people = StandIn(self.world, len(sc.species), 5)
        t = Tongues(self.world, sc, 5)
        comm = np.full((len(sc.species), self.world.size), -1, np.int32)
        t.found(people.found(), comm)
        self.assertEqual(len({t.family(x["id"]) for x in t.languages()}), 1)
        for x in t.languages():                                  # each species speaks it in its own sounds
            allowed = set(t.palettes[x["species"]])
            self.assertTrue(P.lexicon_sounds(t.lex[t.l_anchor[x["id"]]]) <= allowed)

    def test_other_families_share_only_loans(self):
        t = self.tongues
        living = t.languages()
        for x in living:
            for y in living:
                if t.family(x["id"]) != t.family(y["id"]):
                    self.assertEqual(t.compare(x["id"], y["id"])["shared"], 0.0)
        for x in living:
            got = t.compare(x["id"], living[0]["id"])
            self.assertEqual(set(got), {"shared", "borrowed", "intelligibility"})
            self.assertLessEqual(got["shared"] + got["borrowed"], 1.0)

    def test_saved_state_is_compact_and_exact(self):
        t = self.tongues
        saved = t.state()
        self.assertIsInstance(next(iter(saved["lex"].values())), bytes)
        copy = Tongues(self.world, self.sc, 3)
        copy.load(saved)
        self.assertEqual(copy.lex, t.lex)
        self.assertTrue(all(np.array_equal(copy.roots[c], t.roots[c]) and copy.roots[c].dtype == np.int64
                            for c in t.roots))
        self.assertEqual(copy.n_form, t.n_form)
        self.assertTrue(all(np.array_equal(copy.loan[c], t.loan[c]) and copy.loan[c].dtype == np.int64
                            for c in t.loan))

    def test_edit_distance_is_exact(self):
        enc = lambda w: P.encode(w.split())
        from histsim.sim.tongues import edit_distance
        d = edit_distance([enc("p a t a"), enc("p a t a"), enc("a")], [enc("p a t a"), enc("b a t a"), enc("a t")])
        self.assertEqual(d.tolist(), [0, int(P.IDIST[SOUNDS["p"], SOUNDS["b"]]), P.DIST_STEPS])

    def test_place_names(self):
        t, comm = self.tongues, self.comm
        s, r = map(int, np.argwhere(comm >= 0)[0])
        name = t.place_name(s, r)
        self.assertEqual(set(name), {"name", "meaning", "given", "language", "original"})
        self.assertLessEqual(name["given"], self.years)
        self.assertIsNone(t.place_name(s, int(np.flatnonzero(comm[s] < 0)[0])))

    def test_deterministic_and_resumable(self):
        _, again, comm = run(self.world, self.sc, 3, self.years)
        self.assertEqual(digest(again, comm), digest(self.tongues, self.comm))
        _, other, comm2 = run(self.world, self.sc, 4, self.years)
        self.assertNotEqual(digest(other, comm2), digest(self.tongues, self.comm))

        people, t, comm = run(self.world, self.sc, 3, 210)
        saved, saved_comm, saved_pop = t.state(), comm.copy(), people.pop.copy()
        resumed = Tongues(self.world, self.sc, 3)
        resumed.load(saved)
        for year in range(211, self.years + 1):           # the original goes on ...
            people.step(year, comm)
            t.step(year, people.pop, comm)
        final = comm
        people.pop, comm = saved_pop, saved_comm          # ... and the copy picks up from the saved year
        for year in range(211, self.years + 1):
            people.step(year, comm)
            resumed.step(year, people.pop, comm)
        self.assertTrue(np.array_equal(comm, final))
        self.assertEqual(digest(resumed, comm), digest(t, final))
        self.assertEqual(digest(t, final), digest(self.tongues, self.comm))


class Route:
    """Links the biggest language of two families of different species both ways from year 100 on (refreshed
    every heavy step, as the trade network would be), with some ids that must be ignored quietly."""

    def __init__(self):
        self.families = None

    def __call__(self, year, t):
        if year < 100 or year % 25:
            return None
        langs = t.languages()
        if self.families is None:
            first = langs[0]
            other = next(x for x in langs if x["species"] != first["species"] and x["family"] != first["family"])
            self.families = (first["family"], other["family"])
        ends = []
        for fam in self.families:
            mine = sorted((x for x in langs if x["family"] == fam), key=lambda x: (-x["speakers"], x["id"]))
            ends.append(t.l_anchor[mine[0]["id"]])
        a, b = ends
        dead = next(c for c in range(len(t.c_died)) if t.c_died[c] >= 0) if any(d >= 0 for d in t.c_died) else -5
        return [(a, b, 1.0), (b, a, 0.8), (dead, a, 1.0), (-1, b, 1.0), (10 ** 9, a, 1.0), ("x", a, 1.0),
                (a, b, float("nan")), (a, None, 1.0), (a,)]


class TradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        from histsim.sim import world as world_module
        nav = world_module.NAV_Q                      # this checks borrowing along a route, not rivers: keep the old costs
        world_module.NAV_Q = 1e18
        try:
            cls.world = World(Bundle(fixture.make(Path(cls.temp.name) / "world")))
        finally:
            world_module.NAV_Q = nav
        cls.sc = scenario.load(POC)
        cls.years = 400
        cls.route = Route()
        cls.people, cls.tongues, cls.comm = run(cls.world, cls.sc, 3, cls.years, contacts=cls.route)

    @classmethod
    def tearDownClass(cls):
        cls.world = None
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def test_no_contacts_change_nothing(self):
        _, plain, comm = run(self.world, self.sc, 3, 200)
        junk = lambda year, t: [(-1, 0, 1.0), (10 ** 9, 0, 1.0), (0, 0, 1.0), (0, 1, 0.0)] if year % 50 == 0 else None
        _, junked, comm2 = run(self.world, self.sc, 3, 200, contacts=junk)
        self.assertEqual(digest(junked, comm2), digest(plain, comm))
        self.assertEqual(plain.loans(kind="trade"), [])

    def test_borrowing_follows_the_route(self):
        t = self.tongues
        fa, fb = self.route.families
        trade = t.loans(kind="trade")
        self.assertGreater(len(trade), 10)
        for x in trade:                       # only along the route, between the two families, both ways
            self.assertEqual({t.family(x["from"]), t.family(x["into"])}, {fa, fb})
        self.assertEqual({t.family(x["into"]) for x in trade}, {fa, fb})
        share = sum(x["meaning"] in TRADE_WORDS for x in trade) / len(trade)
        self.assertGreater(share, 3 * len(TRADE_WORDS) / t.M)       # trade words travel far more readily
        a = max((x for x in t.languages() if x["family"] == fa), key=lambda x: x["speakers"])["id"]
        b = max((x for x in t.languages() if x["family"] == fb), key=lambda x: x["speakers"])["id"]
        got = t.compare(a, b)
        self.assertEqual(got["shared"], 0.0)                        # loans are never shared roots
        self.assertGreater(got["borrowed"], 0.0)
        held = sum(t.loans_between(x["id"], b, kind="trade")["held"]
                   for x in t.languages() + [{"id": l} for l in range(len(t.l_name)) if t.l_died[l] >= 0]
                   if t.family(x["id"]) == fa)
        self.assertGreater(held, 0)

    def test_contacts_are_saved_and_resume_exactly(self):
        people, t, comm = run(self.world, self.sc, 3, 260, contacts=self.route)
        saved, saved_comm, saved_pop = t.state(), comm.copy(), people.pop.copy()
        self.assertEqual(saved["trade"].shape[1], 3)
        resumed = Tongues(self.world, self.sc, 3)
        resumed.load(saved)
        self.assertEqual(resumed.trade, t.trade)
        self.assertEqual(resumed.loan_log, t.loan_log)
        old = dict(saved)
        del old["trade"], old["loan_log"]                 # a state saved before M3 still loads
        Tongues(self.world, self.sc, 3).load(old)
        people.pop, comm = saved_pop, saved_comm
        for year in range(261, self.years + 1):
            people.step(year, comm)
            given = self.route(year, resumed)
            if given is not None:
                resumed.set_contacts(given)
            resumed.step(year, people.pop, comm)
        self.assertEqual(digest(resumed, comm), digest(self.tongues, self.comm))
        self.assertEqual(resumed.loan_log, self.tongues.loan_log)

    def test_upgma_and_tree_check(self):
        d = np.array([[0, .1, .6, .6], [.1, 0, .6, .6], [.6, .6, 0, .2], [.6, .6, .2, 0]])
        self.assertEqual(treecheck.upgma(d)[:2], [frozenset({0, 1}), frozenset({2, 3})])
        got = treecheck.tree_recovery(self.tongues, shuffles=5)
        self.assertEqual(set(got), {"recovered", "shuffled", "splits", "triplets", "triplets_shuffled", "families"})
        for value in (got["recovered"], got["shuffled"]):
            self.assertTrue(value is None or 0.0 <= value <= 1.0)


if __name__ == "__main__":
    unittest.main()
