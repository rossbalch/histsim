"""Write vectors.txt: what the Python engine draws, for the Rust draws to be held against.
    python legacy/core-tests/vectors.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "legacy" / "python"))
from histsim.sim import rng

CASES = [(1, "peoples.settle", 0, 0), (1, "peoples.contact", 2803, 0), (12345, "tongues/innovate", 4000, 987654),
         (0, "", 0, 0), (-7, "economy.lose", 50, -3), (2 ** 40, "a system with a long name " * 6, 3999, 1)]   # (over one block)
IDS = [0, 1, 2, 1000, 70340, 436153, 2 ** 40 + 5, 2 ** 63 - 1]

lines = []
for seed, system, year, salt in CASES:
    lines.append("\t".join(map(str, (seed, system, year, salt, rng._key(seed, system, year, salt),
                                     *[f"{i}:{float(v).hex()}" for i, v in zip(IDS, rng.uniform(seed, system, year, IDS, salt))]))))
(Path(__file__).resolve().parents[2] / "core" / "tests" / "vectors.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
print(len(lines), "cases")
