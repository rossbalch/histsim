"""Hold the Rust sound layer against Python's: lexicons are made up, changed over many steps, borrowed from and added
to, with both sides drawing the same stream.
    python legacy/core-tests/sounds.py [cases]"""

import json
import subprocess
import sys

from stream import Stream
from towns import ROOT, build
from histsim.sim import tongues_sounds as S
from histsim.sim import tongues_found  # noqa: F401  (adds the nasalise and soften templates)

STEPS = 60
DRIFTS = [None, {"nasalise": 1.0, "soften": 1.0, "vowel": 2.0, "voicing": 0.3, "apocope": 3.0}]


class Ordered(set):
    """A set read in ascending order, as the Rust one is (a few templates choose from the palette's own order)."""

    def __iter__(self):
        return iter(sorted(set.__iter__(self)))


def made_up(case: int):
    """A palette, a lexicon of the sounds of part of it, and the length it should keep to."""
    rng = Stream(case, "made-up", 0)
    cons = [c for c in S.CONS if rng.random() < (0.35 if case % 3 else 0.7)] or [S.SOUNDS["t"]]
    vowels = [v for v in S.VOWELS if rng.random() < 0.55] or [S.SOUNDS["a"]]
    # (the lexicon is made from part of the palette, so that there are sounds to bring back)
    used_c = [c for c in cons if rng.random() < 0.85] or cons
    used_v = [v for v in vowels if rng.random() < 0.85] or vowels
    words = []
    while len(words) < 120:
        w = S.make_word(rng, used_c, [1 / len(used_c)] * len(used_c), used_v, [1 / len(used_v)] * len(used_v),
                        1 + rng.integers(3), 0.4, 0.2, S.ONSETS)
        if S.ok(w):
            words.append(w)
    lex = "#" + "#".join(words) + "#"
    return sorted(cons + vowels), lex, S.mean_length(lex)


def theirs(case: int, palette: list, lex: str, target: float):
    rng = Stream(case, "sounds", 0)
    drift = DRIFTS[case % 2]
    steps = []
    for step in range(STEPS):
        rule = S.propose(rng, palette, lex, target, drift)
        entry = {}
        if rule is not None:
            lex = S.apply(S.compile_rule(rule), lex)
            entry = {"t": rule["t"], "rule": S.describe(rule), "lex": lex}
        word = S.coin(rng, lex, {"coda": 0.5, "cluster": 0.4}, 1 + step % 3)
        # a word of some other tongue, heard and made sayable
        far = "".join(S.CH[rng.integers(S.NS)] for _ in range(2 + rng.integers(11)))
        heard = S.adapt(far, S.lexicon_sounds(lex))
        mended = S.repair(far, S.commonest_vowel(lex))
        entry |= {"coin": word, "spelt": S.spell(word), "heard": heard, "mended": mended, "far": S.spell(far),
                  "ok": [S.ok(far), S.ok(heard)]}
        steps.append(entry)
    return steps


def main(cases: int) -> int:
    S.set = Ordered
    build()
    exe = next(p for p in (ROOT / "core" / "target" / "release" / "examples").glob("sounds*")
               if p.suffix in ("", ".exe"))
    same, rules, changed = 0, {}, 0
    for case in range(cases):
        palette, lex, target = made_up(case)
        given = {"case": case, "palette": palette, "lex": lex, "target": target, "steps": STEPS,
                 "drift": DRIFTS[case % 2]}
        done = subprocess.run([str(exe)], input=json.dumps(given), capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            print(done.stderr)
            return 1
        ours = json.loads(done.stdout)
        last = lex
        for step, (a, b) in enumerate(zip(ours, theirs(case, palette, lex, target))):
            if a != b:
                keys = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
                print(f"FAIL case {case} step {step}: {keys}")
                for k in keys:
                    print("  rust  ", repr(a.get(k))[:300])
                    print("  python", repr(b.get(k))[:300])
                return 1
            same += len(b)
            if "t" in b:
                rules[b["t"]] = rules.get(b["t"], 0) + 1
                changed += b["lex"] != last
                last = b["lex"]
    print(f"{same} values the same over {cases} lexicons; {changed} changes altered a lexicon")
    print("  rules drawn:", ", ".join(f"{k} {v}" for k, v in sorted(rules.items())))
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 300))
