"""Write the tables the Rust engine takes from the Python one until it owns them.
    python core/data/make.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from histsim.sim import commodities

# a good's id and its path in the commodity tree: all a scenario's knacks are checked against (the tree itself: stage 3)
Path(__file__).with_name("commodities.tsv").write_text(
    "".join(f"{c.id}\t{c.path}\n" for c in commodities.TREE), encoding="utf-8", newline="\n")
