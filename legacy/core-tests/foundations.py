"""Hold the Rust language foundations against Python's: words drawn from each model, what each lineage may not say or
use, repairs, borrowed sounds and scores, both sides drawing the same stream.
    python legacy/core-tests/foundations.py [words per foundation]"""

import json
import subprocess
import sys

import numpy as np

from stream import Stream
from towns import ROOT, build
from histsim.sim import tongues_found as F
from histsim.sim import tongues_sounds as S

POS = ("N", "V", "A", "F")


def theirs(name: str, count: int):
    fd = F.get(name)
    rng = Stream(count, "foundations", 0, F.NAMES.index(name))
    np.random.default_rng = lambda *_: Stream(0, "typical", 0)      # (the sample behind `typical`)
    drawn = []
    for i in range(count):
        lo = 2 + rng.integers(3)
        drawn.append(fd.draw(rng, POS[i % 4] if i % 5 else "all", lo, lo + 1 + rng.integers(5)))
    words = [w for w in drawn if w]
    # words of any sounds, as another tongue's might be, heard and mended
    mended, bad = [], []
    for i in range(count):
        far = "".join(S.CH[fd.palette[rng.integers(len(fd.palette))]] for _ in range(2 + rng.integers(9)))
        heard = S.adapt(far, set(fd.palette))
        mended.append(S.repair(heard, fd.epenthetic, S.T.MAX_WORD, fd.bad))
        m = fd.bad.search(far)
        n = fd.bad_coin.search(far)
        bad.append([m and [m.start(), m.end()], n and [n.start(), n.end()], fd.is_real(far)])
    lex = "#" + "#".join(words) + "#"
    scores = [fd.score(w) for w in words[:100]]
    fd.lex_score(lex)
    return {"drawn": drawn, "mended": mended, "bad": bad,
            "score": scores, "lex": [fd.lex_score(lex), fd.typical], "endings": fd.endings,
            "weights": fd.ending_weights.tolist()}


def close(a, b) -> bool:
    return abs(a - b) <= 2e-6 * max(1.0, abs(b))


def main(count: int) -> int:
    build()
    exe = next(p for p in (ROOT / "core" / "target" / "release" / "examples").glob("foundations*")
               if p.suffix in ("", ".exe"))
    same, failed = 0, 0
    for name in F.NAMES:
        given = {"name": name, "number": F.NAMES.index(name), "count": count, "data": str(F.PATH)}
        done = subprocess.run([str(exe)], input=json.dumps(given), capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            print(done.stderr)
            return 1
        ours, python = json.loads(done.stdout), theirs(name, count)
        for key, b in python.items():
            a = ours[key]
            if key in ("score", "lex", "weights"):
                wrong = [i for i, (x, y) in enumerate(zip(a, b)) if not close(x, y)]
            else:
                wrong = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
            if len(a) != len(b) or wrong:
                i = wrong[0] if wrong else min(len(a), len(b))
                print(f"FAIL {name} {key}: {len(wrong)} differ; at {i}: rust {a[i:i + 1]!r}, python {b[i:i + 1]!r}")
                failed += 1
            same += len(b) - len(wrong)
        print(f"  {name}: {sum(map(bool, python['drawn']))} drawn of {count},"
              f" {sum(r[2] for r in python['bad'])} of {count} chance words taken for real ones")
    print(f"{same} values the same")
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 600))
