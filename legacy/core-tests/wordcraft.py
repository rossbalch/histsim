"""Hold the Rust founding of languages and making of names against Python's (legacy/python/histsim/sim/tongues.py), with both sides
drawing the same stream.
    python legacy/core-tests/wordcraft.py [lineages]"""

import json
import subprocess
import sys
from types import SimpleNamespace

import numpy as np

from stream import Stream
from towns import ROOT, build
from histsim.sim import tongues as G
from histsim.sim import tongues_found as F
from histsim.sim import tongues_sounds as S


class Draws(Stream):
    """Stream with the ways of asking that founding and naming use."""

    def permutation(self, x):
        items = Stream.permutation(self, x) if np.ndim(x) == 0 else np.array(x)[Stream.permutation(self, len(x))]
        return items

    def integers(self, low, high=None):
        return self.below(low) if high is None else low + self.below(high - low)


def made_palette(rng) -> list[int]:
    cons = [c for c in S.CONS if rng.random() < 0.4]
    vowels = [v for v in S.VOWELS if rng.random() < 0.5]
    return sorted((cons if len(cons) >= 4 else [0, 2, 4, 23]) + (vowels if len(vowels) >= 2 else [37, 38]))


def theirs(case: int, found: str | None, palette: list[int], other: list[int]):
    G.rng = SimpleNamespace(generator=lambda *a: g, uniform=G.rng.uniform)
    g = Draws(case, "wordcraft", 0)
    t = G.Tongues.__new__(G.Tongues)
    t.seed, t.next_root, t.M = case, 0, len(G.MEANINGS)
    t._at = {m: i for i, m in enumerate(G.MEANINGS)}
    t.foundations = [F.get(found)] if found else []
    t.found_names = [found] if found else []
    f = 0 if found else -1
    lex, _, traits = t._proto_found(0, 0) if found else t._proto(0, palette)
    words = lex[1:-1].split("#")
    out = {"lex": lex, "traits": [traits["coda"], traits["cluster"], traits["head_first"], traits["length"]],
           "adapted": t._adapt_lexicon(lex, 0) if t.__dict__.setdefault("palettes", [other]) else None}
    head_first = traits["head_first"]
    places, people, named = [], [], []
    for i in range(150):
        form, meaning = t._coin_place(g, words, int(g.integers(1 << len(G.FEATURES))), f, head_first, lex, i % 3 > 0)
        fitted = t._fit_name(form, f, lex)
        places.append([form, meaning, fitted, t.spell_name(fitted, f)])
        a, b = (G.PERSON_PARTS[g.integers(len(G.PERSON_PARTS))] for _ in range(2))
        form, gloss = t._person_form(words, f, a, b, g.random(), g.random(), lex)
        people.append([form, gloss, t.spell_name(form, f)])
    t._language_parts = lambda lid: (words, lex, f, head_first)
    named = [t.name_word(0, m) for m in G.MEANINGS]
    pairs = [(G.MEANINGS[g.integers(len(G.MEANINGS))], G.MEANINGS[g.integers(len(G.MEANINGS))]) for _ in range(100)]
    compounds = [t.name_compound(0, a, b) for a, b in pairs]
    far = [[words[g.integers(len(words))], words[g.integers(len(words))]] for _ in range(200)]
    apart = G.edit_distance([p[0] for p in far], [p[1] for p in far]).tolist()
    return {**out, "places": places, "people": people, "named": named, "compounds": compounds, "apart": apart}


def main(cases: int) -> int:
    build()
    exe = next(p for p in (ROOT / "core" / "target" / "release" / "examples").glob("wordcraft*")
               if p.suffix in ("", ".exe"))
    names = [None, *F.NAMES]
    same, failed = 0, 0
    for case in range(cases):
        found = names[case % len(names)]
        pick = Stream(case, "palettes", 0)
        palette, other = made_palette(pick), made_palette(pick)
        given = {"case": case, "found": found, "palette": palette, "other": other, "data": str(F.PATH)}
        done = subprocess.run([str(exe)], input=json.dumps(given), capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            print(done.stderr[:2000])
            return 1
        ours, python = json.loads(done.stdout), theirs(case, found, palette, other)
        for key, b in python.items():
            a = ours[key]
            if a == b:
                same += len(b)
                continue
            i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            print(f"FAIL case {case} ({found}) {key} at {i}: rust {a[i:i + 1]!r}, python {b[i:i + 1]!r}"[:500])
            failed += 1
        if failed > 5:
            break
    print(f"{same} values the same over {cases} lineages")
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 38))
