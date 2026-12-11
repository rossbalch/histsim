"""Write core/data/tables.json from the Python tables of goods, recipes and technologies, so that there is one list of
them while both programs live. Run after changing commodities.py or industry.py:
    python core/tools/tables.py"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from histsim.sim import commodities as K          # noqa: E402
from histsim.sim import industry as I             # noqa: E402

goods = [{"id": c.id, "path": c.path, "value": c.value, "bulk": c.bulk, "perishable": c.perishable,
          "needs": [[k, v] for k, v in c.needs.items()], "tech": K.tech_of(c), "needed": sorted(K.tech_needed(c))}
         for c in K.TREE]
recipes = [{"id": r.id, "tech": r.tech, "inputs": [list(x) if isinstance(x, tuple) else [x] for x in r.inputs],
            "value": r.value, "bulk": r.bulk, "perishable": r.perishable, "arms": r.arms} for r in I.RECIPES]
techs = [{"id": t.id, "name": t.name, "age": t.age, "requires": list(t.requires), "fx": dict(t.fx)} for t in K.TECHS]
out = ROOT / "core" / "data" / "tables.json"
out.write_text(json.dumps({"goods": goods, "recipes": recipes, "fuels": list(I.FUELS), "techs": techs},
                          separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
print(f"{len(goods)} goods, {len(recipes)} recipes, {len(techs)} technologies, {out.stat().st_size} bytes")
