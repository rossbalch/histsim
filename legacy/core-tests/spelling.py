"""Hold the Rust spelling schemes against Python's over made-up words (any sound in any place).
    python legacy/core-tests/spelling.py [words]"""

import json
import subprocess
import sys

from stream import Stream
from towns import ROOT, build
from histsim.sim import tongues_found as F
from histsim.sim import tongues_sounds as S


def words(count: int) -> list[str]:
    rng = Stream(7, "spelling", 0)
    # the sounds the schemes treat specially come up more often
    often = [S.SOUNDS[t] for t in ("a", "e", "i", "o", "u", "@", "an", "on", "w", "j", "k", "s", "r", "n", "ng",
                                   "g", "h", "t", "sh", "m", "l", "p", "y", "oe", "ae", "ih", "en", "d", "ʔ")]
    out = []
    for _ in range(count):
        word = []
        for _ in range(1 + rng.integers(8)):
            if word and rng.random() < 0.12:
                word.append(word[-1])                    # (long vowels and doubled consonants)
            else:
                word.append(often[rng.integers(len(often))] if rng.random() < 0.7 else rng.integers(S.NS))
        out.append("".join(S.CH[i] for i in word))
    return out


def main(count: int) -> int:
    build()
    exe = next(p for p in (ROOT / "core" / "target" / "release" / "examples").glob("spelling*")
               if p.suffix in ("", ".exe"))
    given = words(count)
    schemes = [None, *F.SCHEMES]
    done = subprocess.run([str(exe)], input=json.dumps({"words": given, "schemes": schemes}), capture_output=True,
                          text=True, encoding="utf-8")
    if done.returncode:
        print(done.stderr)
        return 1
    ours = json.loads(done.stdout)
    wrong, same = {}, 0
    for w, word in enumerate(given):
        for s, scheme in enumerate(schemes):
            for n, name in enumerate((False, True)):
                a, b = ours[w][s][n], F.spell(word, scheme, name)
                if a == b:
                    same += 1
                else:
                    wrong.setdefault(scheme, []).append(([S.TOKEN[S.CODE[c]] for c in word], name, a, b))
    for scheme, bad in wrong.items():
        print(f"FAIL {scheme}: {len(bad)} differ")
        for tokens, name, a, b in sorted(bad, key=lambda x: len(x[0]))[:3]:
            print(f"   {' '.join(tokens)} (name={name}): rust {a!r}, python {b!r}")
    print(f"{same} spellings the same ({count} words, {len(schemes)} fashions)")
    print("FAIL" if wrong else "PASS")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 100000))
