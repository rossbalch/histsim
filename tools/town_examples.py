"""Draw example settlements: python tools/town_examples.py <folder>."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from histsim import townplan
from histsim.sim import tongues_found as F

# (file, language of its name, caption, spec)
EXAMPLES = [
    ("1-river-capital", "french", "Mild river-mouth capital, 7,500 people: timber and tile, winding lanes, stone walls",
     dict(seed=11, population=7500, temp=10, rain=800, wooded=0.45, coast=180, river=True, capital=True, walls=True,
          shape="sprawl", hills=0.55,
          tradition="lanes", accent="#3f5f9a")),
    ("2-canyon-port", "arabic", "Hot, dry canyon port, 2,200 people: mud brick, flat roofs, courtyard houses",
     dict(shape="sprawl", seed=23, population=2200, temp=24, rain=140, relief="canyon", wooded=0.03, coast=180, walls=True,
          tradition="courts", accent="#2f8f9a")),
    ("3-northern-haven", "norse", "Cold coast village, 450 people: turf-roofed longhouses, palisade",
     dict(shape="ribbon", hills=0.5, seed=5, population=450, temp=0.5, rain=600, wooded=0.25, coast=90, walls=True, tradition="halls",
          accent="#8f3b2f")),
    ("4-river-rings", "polynesian", "Hot, wet river village, 900 people: thatched round houses in rings",
     dict(seed=31, population=900, temp=26, rain=2400, wooded=0.8, wetland=True, river=True, tradition="rings",
          accent="#c77a2e")),
    ("5-mountain-town", "german", "Mountain town, 1,600 people: stone and slate, hemmed in by crags",
     dict(shape="sprawl", seed=8, population=1600, temp=6, rain=900, relief="mountain", wooded=0.4, river=True, walls=True,
          tradition="lanes", accent="#4f6e4a")),
    ("6-planned-city", "latin", "Warm plain city, 5,000 people: laid out on a grid, clay tile",
     dict(seed=17, population=5000, temp=17, rain=650, wooded=0.2, river=True, walls=True, capital=True,
          tradition="grid", accent="#8a2f4a")),
    ("7-cavern-city", "german", "City under the mountain, 3,500 people: dressed stone, a chasm and a still lake, lamplight and fungus farms",
     dict(shape="sprawl", seed=41, population=3500, temp=9, rain=600, relief="cavern", wooded=0.35, capital=True, tradition="lanes",
          accent="#c58b2c")),
    ("8-desert-oasis", "turkish", "Open desert, 1,100 people: an oasis, mud-brick courts, a caravanserai and a caravan camp",
     dict(shape="sprawl", seed=12, population=1100, temp=27, rain=60, relief="dunes", oasis=True, wooded=0.02, walls=True,
          tradition="courts", accent="#8f3b2f")),
    ("9-ice-shore", "russian", "Frozen shore, 260 people: domed snow houses, drying racks, boats drawn up on the ice",
     dict(shape="ribbon", seed=27, population=260, temp=-14, rain=150, wooded=0.0, coast=180, tradition="domes", accent="#a8452f")),
    ("10-hill-city", "swahili", "Hill city, 3,000 people: sprawling along its roads, terraced, a citadel on the crag",
     dict(seed=52, population=3000, temp=18, rain=700, relief="hills", hills=1.0, wooded=0.3, capital=True, walls=True,
          shape="sprawl", tradition="lanes", accent="#2f6f8a")),
]


def town_name(language: str, seed: int) -> str:
    fd, g = F.get(language), np.random.default_rng(seed)
    while True:
        word = fd.draw(g, "N", 5, 8)
        if word:
            return F.tidy_name(F.spell(word, language, True))


def town_words(language: str, seed: int, count: int = 16) -> list[str]:
    fd, g = F.get(language), np.random.default_rng(seed + 1000)
    out: list[str] = []
    while len(out) < count:
        word = fd.draw(g, "N", 4, 7)
        if word:
            name = F.tidy_name(F.spell(word, language, True))
            if name not in out:
                out.append(name)
    return out


def main():
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    cards = []
    for file, language, caption, spec in EXAMPLES:
        start = time.time()
        svg = townplan.draw(dict(spec, name=town_name(language, spec["seed"]), words=town_words(language, spec["seed"])))
        (folder / f"{file}.svg").write_text(svg, encoding="utf-8")
        print(f"{file}: {len(svg) // 1024} KB, {time.time() - start:.1f} s")
        cards.append(f'<figure><a href="{file}.svg"><img src="{file}.svg" alt="{caption}"></a><figcaption>{caption}</figcaption></figure>')
    (folder / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><title>Settlement examples</title><style>body{margin:0;padding:16px;background:#201c18;color:#eee;font:15px Georgia,serif}"
        "figure{margin:0 0 28px}img{width:100%;height:auto;border-radius:6px}figcaption{padding-top:6px}</style>"
        "<p>Click a plan to open it on its own, where it can be zoomed.</p>" + "".join(cards), encoding="utf-8")


if __name__ == "__main__":
    main()
