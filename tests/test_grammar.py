"""Grammar, the reading of short English, and the dictionary export."""

import csv
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from histsim import scenario
from histsim.bundle import Bundle
from histsim.export_dictionary import dictionary_zip, entries, find_language, main_languages
from histsim.sim import extended as X
from histsim.sim import grammar as G
from histsim.sim import tongues_sounds as P
from histsim.sim import vocabulary as V
from histsim.sim.engine import Simulation
from histsim.sim.tongues_words import MEANINGS

from . import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"


class Reading(unittest.TestCase):
    def test_a_full_sentence(self):
        c = G.parse("The old dogs did not see our two fish?")
        self.assertEqual(c["subject"], {"adjectives": ["old"], "head": "dog", "plural": True})
        self.assertEqual((c["verb"], c["tense"], c["negated"], c["question"]), ("see", "past", True, True))
        self.assertEqual(c["object"], {"owner": {"head": "we"}, "count": "two", "head": "fish", "plural": True})

    def test_being_asking_and_owning(self):
        self.assertEqual(G.parse("the stone was old")["quality"], "old")
        self.assertEqual(G.parse("where is my home?")["subject"]["owner"], {"head": "I"})
        self.assertEqual(G.parse("who sees the dog?")["subject"], {"head": "who"})
        self.assertEqual(G.parse("the mother's house")["subject"]["owner"]["head"], "mother")
        self.assertEqual(G.parse("the king built seven ships")["object"], {"count": "seven", "head": "ship", "plural": True})
        self.assertEqual(G.parse("the wolves ran")["verb"], "run")
        self.assertEqual(G.parse("we will sing")["tense"], "future")

    def test_what_it_cannot_read_is_said(self):
        for text in ("", "the telephone rang", "the old", "x" * 500, "my", "dog dog dog"):
            with self.assertRaises(ValueError, msg=text):
                G.parse(text)

    def test_every_saying_reads(self):
        for text in G.SAYINGS:
            G.parse(text.replace("the name of the mountain", "the mountain's name"))


class Spoken(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        bundle = Bundle(fixture.make(Path(cls.temp.name) / "world"))
        cls.sim = Simulation(scenario.load(POC), bundle)
        cls.sim.run(600)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def test_grammar_follows_its_own_rules(self):
        t = self.sim.tongues
        clause = G.parse("the big dog saw the fish")
        for x in t.languages():
            speech = G.Speech(t, x["id"])
            gloss = speech.say(clause)["gloss"]
            at = {key: next(i for i, g in enumerate(gloss) if key in g) for key in ("dog", "see", "fish", "big")}
            order = "".join(sorted("SVO", key=lambda k: at[{"S": "dog", "V": "see", "O": "fish"}[k]]))
            self.assertEqual(order, speech.traits["order"], x["name"])
            self.assertEqual(at["big"] > at["dog"], speech.traits["adjective_last"], x["name"])
            self.assertTrue(speech.say(clause)["text"].endswith("."))
            for line in speech.describe():
                self.assertNotIn("--", line)

    def test_little_words_can_be_said_alone(self):
        t = self.sim.tongues
        for x in t.languages():
            speech = G.Speech(t, x["id"])
            for role in G.ROLES:
                if speech.traits[role] in ("before", "after"):
                    self.assertIsNone(speech.shape.search(speech.markers[role]), (x["name"], role))

    def test_reading_the_grammar_changes_nothing_and_repeats(self):
        t = self.sim.tongues
        before = self.sim.digest()
        first = dictionary_zip(self.sim, main_languages(self.sim))
        self.assertEqual(dictionary_zip(self.sim, main_languages(self.sim)), first)
        self.assertEqual(self.sim.digest(), before)
        lid = t.languages()[0]["id"]
        self.assertEqual(G.Speech(t, lid).say(G.parse("we will not die")),
                         G.Speech(t, lid).say(G.parse("we will not die")))

    def test_the_dictionary_holds_every_meaning(self):
        t = self.sim.tongues
        lid = max(t.languages(), key=lambda x: x["speakers"])["id"]
        words = entries(self.sim, lid)
        self.assertEqual([e["meaning"] for e in words], list(MEANINGS) + V.WIDER)
        self.assertTrue(all(e["word"] for e in words))
        with zipfile.ZipFile(io.BytesIO(dictionary_zip(self.sim, [lid]))) as z:
            self.assertEqual(sorted(z.namelist()), ["dictionary.md", "words.csv"])
            text = z.read("dictionary.md").decode("utf-8")
            rows = list(csv.DictReader(io.StringIO(z.read("words.csv").decode("utf-8-sig"))))
        self.assertEqual(len(rows), len(MEANINGS) + len(V.WIDER))
        for heading in ("## Grammar", "## Sayings", f"## English to {t.l_name[lid]}", f"## {t.l_name[lid]} to English"):
            self.assertIn(heading, text)
        self.assertEqual(find_language(self.sim, t.l_name[lid]), lid)
        self.assertEqual(find_language(self.sim, str(lid)), lid)
        with self.assertRaises(ValueError):
            find_language(self.sim, "no such tongue")

    def test_wider_words_can_be_said_and_come_from_the_history(self):
        t = self.sim.tongues
        for x in t.languages():
            wider = X.of(t)
            sounds = [wider.word(x["id"], m)[0] for m in V.WIDER[::40]]
            shape = G.Speech(t, x["id"]).shape
            for word in sounds:
                self.assertTrue(P.ok(word, P.T.MAX_WORD, shape), (x["name"], P.spell(word)))
            t._wider = None                                  # worked out again from nothing: the same
            self.assertEqual([X.of(t).word(x["id"], m)[0] for m in V.WIDER[::40]], sounds)

    def test_wider_words_seldom_sound_alike(self):
        t = self.sim.tongues
        for x in t.languages():
            speech = G.Speech(t, x["id"])
            words = [speech.write(speech.word(m)) for m in V.WIDER]
            self.assertGreater(len(set(words)) / len(words), 0.99, x["name"])

    def test_wider_words_survive_saving_and_replay(self):
        t = self.sim.tongues
        lid = max(t.languages(), key=lambda x: x["speakers"])["id"]
        said = [X.of(t).word(lid, m) for m in V.WIDER[::25]]
        state = t.state()
        t.load(state)
        self.assertEqual([X.of(t).word(lid, m) for m in V.WIDER[::25]], said)
        again = self.sim.fork(500)
        again.run(self.sim.year - 500)
        self.assertEqual([X.of(again.tongues).word(lid, m) for m in V.WIDER[::25]], said)

    def test_the_recorded_changes_are_those_the_basic_words_went_through(self):
        t = self.sim.tongues
        heard = [c for c in t.lex if t.changes_of(c, t.year)]
        self.assertTrue(heard)
        for c in heard[:20]:
            years = [y for y, _ in t.changes_of(c, t.year)]
            self.assertEqual(years, sorted(years))
            self.assertTrue(all(x in t.rules for _, x in t.changes_of(c, t.year)))

    def test_every_wider_meaning_is_listed_once(self):
        self.assertEqual(len(set(V.WIDER) | set(MEANINGS)), len(V.WIDER) + len(MEANINGS))
        for word, _, _, recipe in V.CONCEPTS:
            for part in recipe:
                self.assertTrue(part in MEANINGS or not V.CONCEPTS[V.INDEX[part]][3], (word, part))

    def test_a_daughter_mostly_keeps_its_mothers_grammar(self):
        t = self.sim.tongues
        pairs = [(l, t.l_parent[l]) for l in range(len(t.l_name)) if t.l_parent[l] >= 0]
        same = total = 0
        for child, mother in pairs:
            a, b = G.traits(t, child), G.traits(t, mother)
            same += sum(a[k] == b[k] for k in G.FIELDS)
            total += len(G.FIELDS)
        if total:
            self.assertGreater(same / total, 0.85)
        json.dumps([G.traits(t, l) for l in range(len(t.l_name))])


if __name__ == "__main__":
    unittest.main()
