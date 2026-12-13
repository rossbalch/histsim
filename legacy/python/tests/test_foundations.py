"""Language foundations (docs/archive/tuning-design.md, Part L): founding languages in the sound style of real ones."""

import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.scenario import ScenarioError
from histsim.sim import tongues_found as F
from histsim.sim import tongues_sounds as P
from histsim.sim.tongues import Tongues
from histsim.sim.world import World
from tests import fixture
from tests.test_tongues import digest, run

POC = scenario.ROOT / "scenarios" / "poc.toml"
SECOND = scenario.ROOT / "scenarios" / "second.toml"


class FoundationData(unittest.TestCase):
    def test_every_foundation_loads_with_its_marks(self):
        sounds = {name: {P.TOKEN[i] for i in F.get(name).palette} for name in F.NAMES}
        self.assertTrue({"an", "on", "y", "oe"} <= sounds["french"])           # nasal and front rounded vowels
        self.assertTrue({"tj", "rj", "ih"} <= sounds["russian"])               # soft consonants, y
        self.assertTrue({"mb", "nd", "ngg"} <= sounds["swahili"])              # prenasalised stops
        self.assertEqual(F.get("japanese").finals & set(P.CONS), {P.SOUNDS["n"]})   # open syllables
        self.assertEqual(F.get("swahili").finals & set(P.CONS), set())
        self.assertEqual({t for t in sounds["polynesian"] if not P.KIND[P.SOUNDS[t]]}, set("pkhmnlwʔ"))   # few consonants
        self.assertEqual(F.get("polynesian").finals & set(P.CONS), set())
        self.assertIn(P.SOUNDS["s"], F.get("latin").finals)
        self.assertEqual(set(F.NAMES), set(scenario.FOUNDATIONS))

    def test_coined_words_are_new_and_in_style(self):
        for name in F.NAMES:
            fd = F.get(name)
            g = np.random.default_rng(7)
            words = [fd.draw(g, pos, 2, 9) for pos in "NVAF" * 60]
            self.assertTrue(all(w for w in words), name)
            self.assertFalse(any(fd.is_real(w) for w in words), name)
            self.assertTrue(all(P.ok(w, P.T.MAX_WORD, fd.bad) for w in words), name)
            # a lexicon of them sounds most like its own foundation
            lex = "#" + "#".join(words) + "#"
            scores = [F.get(other).lex_score(lex) for other in F.NAMES]
            self.assertEqual(F.NAMES[int(np.argmax(scores))], name)

    def test_real_words_are_refused(self):
        fd = F.get("russian")
        # the source's word for water (as sounds); kept only as a checksum, so we can only ask about it
        self.assertTrue(fd.is_real(P.encode("v a d a".split())))
        self.assertTrue(fd.is_real(P.encode("v a t a".split())))              # nor a near miss of it
        self.assertFalse(fd.is_real(P.encode("p a l u k".split())))

    def test_the_file_keeps_no_word_list(self):
        import json
        data = json.loads(F.PATH.read_text(encoding="utf-8"))
        self.assertEqual(set(data), {"format", "version", "about", "foundations", "spelt", "spelt_later", "spelt_more"})
        for name in F.NAMES:
            self.assertNotIn("real", data["foundations"][name])
            self.assertTrue(all(n >= 2 for table in data["foundations"][name]["next"].values() for n in table.values()))
        # the filter is lossy: made-up keys are called real at about its false-match rate
        g = np.random.default_rng(1)
        letters = np.array(list("abcdefghiklmnoprstuz"))
        keys = {"".join(g.choice(letters, int(g.integers(5, 9)))) for _ in range(6000)}
        false = sum(F.spelt_real(k) for k in keys) / len(keys)
        self.assertTrue(0.005 < false < 0.06, false)

    def test_real_and_rude_spellings_are_refused(self):
        for word in ("maji", "touch", "Ende", "tante", "Shima", "soko", "aber", "cou", "foot", "one"):
            self.assertTrue(F.spelt_real(word), word)
        for word in ("Fartheef", "Shitheenit", "Boobedouch", "mboo", "paki", "semen", "Semite", "Leet", "Fapesenlew"):
            self.assertTrue(F.rude(word), word)
        self.assertFalse(F.rude("Romanus"))
        fd = F.get("swahili")
        self.assertIsNotNone(fd.bad.search(P.encode("m a jh i".split())))      # maji: no word may become it
        self.assertIsNone(fd.bad.search(P.encode("m a p u k o".split())))

    def test_spelling_follows_the_lineage(self):
        word = P.encode("sh a l o".split())
        spelt = {name: F.spell(word, name) for name in F.NAMES}
        self.assertEqual(spelt["german"], "schalo")
        self.assertEqual(spelt["french"], "chaleau")
        self.assertEqual(spelt["english"], "shalo")
        self.assertGreaterEqual(len(set(spelt.values())), 4)
        self.assertEqual(F.spell(P.encode("t i k u".split()), "japanese"), "chiku")
        self.assertEqual(F.spell(P.encode("k w a".split()), "latin"), "qua")
        self.assertEqual(F.spell(P.encode("n tj a".split()), "russian"), "ntya")
        self.assertEqual(F.spell(P.encode("ng o mb e".split()), "swahili"), "ng'ombe")
        self.assertEqual(F.spell(P.encode("ʔ a l a a ʔ i".split()), "polynesian"), "ʻalāʻi")
        self.assertEqual(F.spell(P.encode("ʔ a l a a ʔ i".split()), "polynesian", True), "alāʻi")
        self.assertEqual(F.spell(P.encode("ʔ a l a".split()), "english", True), "ala")
        self.assertEqual(F.spell(P.encode("k @ w i".split()), "english"), "kewy")          # not ce-, read as se-
        self.assertEqual(F.spell(P.encode("t an r e".split()), "french")[:5], "tandr")     # not anr
        self.assertEqual(F.spell(P.encode("n o v ih j".split()), "russian"), "novy")       # not novyy
        self.assertEqual(F.spell(P.encode("zh ih t".split()), "russian"), "zhit")          # not zhyt
        self.assertEqual(F.spell(P.encode("r u u @".split()), "german"), "ruhe")
        self.assertEqual(F.spell(P.encode("t e a t e r".split()), "german"), "teater")     # no h where none is needed


class LaterFoundations(unittest.TestCase):
    """mayan (Q'eqchi', checked against Tzotzil), elvish (Finnish with Latin) and sylvan (Welsh)."""

    def test_their_marks(self):
        sounds = {name: {P.TOKEN[i] for i in F.get(name).palette} for name in F.LATER}
        self.assertTrue({"k'", "q'", "ch'", "ts'", "ʔ", "q"} <= sounds["mayan"])     # ejectives, uvulars, the catch
        self.assertIn(P.SOUNDS["ʔ"], F.get("mayan").finals)
        self.assertTrue({"dh", "th", "ll", "kh"} <= sounds["sylvan"])
        self.assertFalse({"dh", "th", "ll", "sh", "ch"} & sounds["elvish"])          # a soft, plain inventory
        self.assertEqual(F.get("elvish").finals & set(P.CONS), {P.SOUNDS[c] for c in "lmnrst"})

    def test_new_sounds_stay_one_byte(self):
        self.assertEqual(len(set(P.CH)), P.NS)
        self.assertTrue(all(0x80 <= ord(c) <= 0xFF for c in P.CH))
        word = P.encode("k' a q' ch' o".split())
        self.assertEqual(len(word.encode("latin-1")), 5)
        self.assertEqual([int(P.BYTE[b]) for b in word.encode("latin-1")], [P.CODE[c] for c in word])

    def test_spelling(self):
        self.assertEqual(F.spell(P.encode("k' a ʔ o l a a m".split()), "mayan"), "k'a'olaam")
        self.assertEqual(F.spell(P.encode("ʔ a sh b".split()), "mayan", True), "axb'")
        self.assertEqual(F.spell(P.encode("ʔ a l a ʔ".split()), "mayan", True), "ala")
        self.assertEqual(F.spell(P.encode("k a l e".split()), "elvish"), "calë")
        self.assertEqual(F.spell(P.encode("k w a l i i".split()), "elvish"), "qualí")
        self.assertEqual(F.spell(P.encode("k u dh @ v".split()), "sylvan"), "cwddyf")
        self.assertEqual(F.spell(P.encode("k' a".split()), "english"), "ka")         # no ejective outside its fashion

    def test_real_and_invented_words_are_refused_only_to_their_lineages(self):
        self.assertTrue(F.get("mayan").is_real(P.encode("ch' o ch'".split())))       # Q'eqchi' for earth
        for name in ("Galadriel", "Lothlorien", "Elrond", "Quenya"):
            self.assertTrue(F.spelt_real(name, "elvish"), name)
        self.assertTrue(F.get("elvish").is_real(P.encode("g a l a d r i e l".split())))
        self.assertTrue(F.get("sylvan").is_real(P.encode("g a l a d r i e l".split())))

    def test_a_history_founded_on_them(self):
        temp = tempfile.TemporaryDirectory()
        try:
            world = World(Bundle(fixture.make(Path(temp.name) / "world")))
            sc = scenario.load(POC)
            later = [["mayan", "elvish"], ["sylvan", "mayan"], ["elvish", "sylvan"]]
            sc = replace(sc, species=[dict(sp, foundations=later[k % 3]) for k, sp in enumerate(sc.species)])
            _, t, comm = run(world, sc, 5, 200)
            found = {t.foundation_of(l) for l in range(len(t.l_name)) if t.l_parent[l] < 0}
            self.assertTrue(found <= F.LATER and len(found) >= 2, found)
            copy = Tongues(world, sc, 5)
            copy.load(t.state())
            self.assertEqual(digest(copy, comm), digest(t, comm))
            world = None
        finally:
            try:
                temp.cleanup()
            except PermissionError:
                pass


class MoreLanguages(unittest.TestCase):
    """arabic, norse, greek, turkish, hindi, mandarin and spanish, and "random" in place of a name."""

    def test_spelling(self):
        say = lambda sounds, name: F.spell(P.encode(sounds.split()), name)
        self.assertEqual(say("kh a a l i i", "arabic"), "khālī")
        self.assertEqual(say("th o dh", "norse"), "thoð")
        self.assertEqual(say("k u f a", "greek"), "koupha")
        self.assertEqual(say("ch i sh ih", "turkish"), "çişı")
        self.assertEqual(say("k h a a n", "hindi"), "khaan")
        self.assertEqual(say("jh i a jh a", "mandarin"), "jiazha")
        self.assertEqual(say("k e g i ny a", "spanish"), "queguiña")
        self.assertEqual(F.norm(F.fold("þórðı")), "thordi")

    def test_random_languages_come_from_the_seed_and_are_saved(self):
        temp = tempfile.TemporaryDirectory()
        try:
            world = World(Bundle(fixture.make(Path(temp.name) / "world")))
            sc = scenario.load(POC)
            sc = replace(sc, species=[dict(sp, foundations=["random", "random"], founders=2) for sp in sc.species])
            _, t, comm = run(world, sc, 5, 100)
            drawn = [name for names in t.species_languages for name in names]
            self.assertTrue(set(drawn) <= set(F.NAMES), drawn)
            self.assertEqual(len(set(drawn)), len(drawn))               # all different while there are enough
            self.assertEqual(Tongues(world, sc, 5).species_languages, t.species_languages)
            self.assertNotEqual([Tongues(world, sc, s).species_languages for s in (6, 7)], [t.species_languages] * 2)
            copy = Tongues(world, sc, 6)                                # a saved draw wins over a new one
            copy.load(t.state())
            self.assertEqual(copy.species_languages, t.species_languages)
            self.assertEqual(copy.found_names, t.found_names)
            world = None
        finally:
            try:
                temp.cleanup()
            except PermissionError:
                pass


class FoundedHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.world = World(Bundle(fixture.make(Path(cls.temp.name) / "world")))
        cls.sc = scenario.load(POC)
        cls.people, cls.tongues, cls.comm = run(cls.world, cls.sc, 3, 300)

    @classmethod
    def tearDownClass(cls):
        cls.world = None
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def test_scenarios_name_foundations(self):
        named = [f for sp in self.sc.species for f in sp["foundations"]]
        self.assertEqual(len(named), 7)
        self.assertTrue({"french", "latin", "russian", "swahili", "japanese", "polynesian"} <= set(named))
        self.assertTrue({"english", "german"} & set(named))
        self.assertTrue(all(sp["foundations"] for sp in scenario.load(SECOND).species))

    def test_each_founding_group_speaks_its_foundation(self):
        t = self.tongues
        roots = [l for l in range(len(t.l_name)) if t.l_parent[l] < 0]
        self.assertEqual(sorted(t.foundation_of(l) for l in roots),
                         # (the small test world has room for two founding groups a species)
                         sorted(f for sp in self.sc.species for f in sp["foundations"][:2]))

    def test_languages_keep_their_character(self):
        t = self.tongues
        living = t.languages()
        right = 0
        for x in living:
            lex = t._language_lexicon(x["id"])[0]
            scores = [fd.lex_score(lex) for fd in t.foundations]
            right += t.found_names[int(np.argmax(scores))] == t.foundation_of(x["id"])
        self.assertGreater(right / len(living), 0.9)

    def test_words_are_spelt_in_the_lineages_fashion(self):
        t = self.tongues
        for x in t.languages():
            scheme = t.foundation_of(x["id"])
            lex = t._language_lexicon(x["id"])[0]
            self.assertEqual(t.words(x["id"]), [F.spell(w, scheme) for w in lex[1:-1].split("#")])
            for w in t.words(x["id"]):
                self.assertRegex(w, re.compile(r"^[a-zäöüæßéèêāēīōū']+$"))

    def test_names_are_readable_and_not_repeated_nearby(self):
        t, comm = self.tongues, self.comm
        for s in range(comm.shape[0]):
            for r in np.flatnonzero(comm[s] >= 0)[::7].tolist():
                name = t.place_name(s, r)["name"]
                self.assertTrue(2 <= len(name) <= 16 and name[0].isupper(), name)
        repeated = 0
        rows = np.flatnonzero((t.name_of >= 0).any(0))
        for r in rows.tolist():
            mine = {t.n_form[n] for n in t.name_of[:, r].tolist() if n >= 0}
            others = set()
            for y in self.world.edge_dst[self.world.edge_start[r]:self.world.edge_start[r + 1]].tolist():
                others |= {t.n_form[n] for n in t.name_of[:, y].tolist() if n >= 0}
            repeated += bool(mine & others)
        self.assertLess(repeated / rows.size, 0.1)
        for x in t.languages()[:6]:
            name, gloss = t.person_name(x["id"], "sun", "stone", 0.2, 0.5)
            self.assertTrue(name[0].isupper() and 3 <= len(name) <= 14, name)
            self.assertTrue(gloss)
            self.assertTrue(t.name_compound(x["id"], "big", "home"))
            self.assertTrue(t.name_word(x["id"], "sun"))

    def test_no_name_is_real_or_rude(self):
        t, comm = self.tongues, self.comm
        g = np.random.default_rng(4)
        for x in t.languages():
            names = [t.person_name(x["id"], a, b, float(u), float(v))[0]
                     for a, b, u, v in zip(["sun", "stone", "fire", "moon"] * 5, ["water", "bird", "tree", "red"] * 5,
                                           g.random(20), g.random(20))]
            names += [t.coin_place(x["id"], 1 + 2 + 4, g)[0] for _ in range(20)]
            names += [t.name_word(x["id"], m) for m in ("sun", "moon", "water", "fire")]
            for name in names:
                self.assertFalse(F.rude(name), name)
                if t.foundation_of(x["id"]):
                    self.assertFalse(F.spelt_real(name), name)
        for s in range(comm.shape[0]):
            for r in np.flatnonzero(comm[s] >= 0)[::5].tolist():
                self.assertFalse(F.rude(t.place_name(s, r)["name"]))

    def test_languages_are_named_from_home_or_own_words(self):
        t = self.tongues
        self.assertEqual(len(set(t.l_name)), len(t.l_name))
        self.assertTrue(all(len(n) >= 4 for n in t.l_name), t.l_name)

    def test_events_are_named_in_the_local_tongue(self):
        t, comm = self.tongues, self.comm
        for s, r in np.argwhere(comm >= 0)[::50].tolist():
            here = {t.place_name(x, r)["name"] for x in range(comm.shape[0]) if t.place_name(x, r)}
            self.assertIn(t.local_name(r), here)
        empty = np.flatnonzero((comm < 0).all(0))
        far = [x for x in empty.tolist() if t.local_name(x) is None]
        self.assertTrue(far or not empty.size)                       # empty land far from anyone: made up

    def test_borrowed_words_are_respelt_by_their_new_owners(self):
        t = self.tongues
        word = P.encode("sh a t o".split())
        a = next(l for l in range(len(t.l_name)) if t.foundation_of(l) == "french")
        b = next(l for l in range(len(t.l_name)) if t.foundation_of(l) == "english")
        self.assertNotEqual(t.spell_name(word, t.l_found[a]), t.spell_name(word, t.l_found[b]))

    def test_saved_state_and_resume(self):
        t = self.tongues
        copy = Tongues(self.world, self.sc, 3)
        copy.load(t.state())
        self.assertEqual(copy.l_found, t.l_found)
        self.assertEqual(copy.n_found, t.n_found)
        self.assertEqual(digest(copy, self.comm), digest(t, self.comm))

    def test_two_species_with_one_foundation_speak_unrelated_languages(self):
        sc = replace(self.sc, species=[dict(sp, foundations=["latin"]) for sp in self.sc.species])
        _, t, _ = run(self.world, sc, 3, 1)
        roots = [l for l in range(len(t.l_name)) if t.l_parent[l] < 0]
        self.assertEqual(len(roots), len(sc.species))
        lexes = {t._language_lexicon(l)[0] for l in roots}
        self.assertEqual(len(lexes), len(roots))
        self.assertEqual(len({tuple(t._language_lexicon(l)[1][:5]) for l in roots}), len(roots))

    def test_scenario_checks_foundations(self):
        sp = dict(self.sc.species[0])
        with self.assertRaises(ScenarioError):
            Tongues(self.world, replace(self.sc, species=[dict(sp, foundations=["klingon"])]), 1)
        old = 'foundations = ["english", "french", "polynesian"]'
        text = POC.read_text(encoding="utf-8")
        self.assertIn(old, text)
        text = text.replace(old, 'foundations = ["english", "french", "polynesian", "latin"]')
        path = Path(self.temp.name) / "bad.toml"
        path.write_text(text, encoding="utf-8")
        with self.assertRaises(ScenarioError):
            scenario.load(path)


class OldStyle(unittest.TestCase):
    """A scenario that names no foundation keeps its invented sound palettes."""

    def test_without_foundations(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            world = World(Bundle(fixture.make(Path(temp) / "world")))
            sc = scenario.load(POC)
            sounds = ["p t k b d g m n s h l r w j a e i o u", "k g q t d kh gh m n r z v a o u",
                      "f th s sh h l ll m n r w j a e i ae"]
            sc = replace(sc, species=[dict(sp, foundations=[], sounds=sounds[i].split())
                                      for i, sp in enumerate(sc.species)])
            _, t, comm = run(world, sc, 3, 150)
            _, again, comm2 = run(world, sc, 3, 150)
            self.assertEqual(digest(t, comm), digest(again, comm2))
            self.assertEqual(t.found_names, [])
            self.assertTrue(all(f == -1 for f in t.l_found))
            for x in t.languages():
                self.assertLessEqual(P.lexicon_sounds(t._language_lexicon(x["id"])[0]), set(t.palettes[x["species"]]))
                for w in t.words(x["id"]):
                    self.assertRegex(w, re.compile(r"^[a-zäöüæ']+$"))
                self.assertTrue(t.person_name(x["id"], "sun", "fire", 0.1, 0.5)[0])
            world = None


if __name__ == "__main__":
    unittest.main()
