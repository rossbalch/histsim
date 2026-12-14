"""Hold the Rust languages against Python's: states captured in running histories, one year taken forward on both
sides drawing the same stream.
    python legacy/core-tests/tongues.py [name ...]"""

import sys
from types import SimpleNamespace

import numpy as np

from sails import js, run
from wordcraft import Draws
from histsim.sim import tongues as G
from histsim.sim import tongues_sounds as S

from histsim.sim.realms import Namer  # noqa: E402

from stream import Stream  # noqa: E402
from histsim.sim import extended as X, rng as _rng, vocabulary as V  # noqa: E402

plain_uniform = _rng.uniform
from histsim.sim import grammar  # noqa: E402

SENTENCES = ["the old dog did not see two fish", "did you see my father's red house?", "the wolves ran", "I am cold",
             "where does the river flow?", "who sees the dog?", "what did you see?", "she will not eat the bread",
             "the king's three sons fought the sea", "the stone was not black", "we don't know them", "is it warm?",
             "dogs bite men here", "the wood isn't wet", "mountains", "colour of the sun", "the old", "a big red",
             "his", "blorp", "the dog the cat sees", "this is good", "that", "people sing many songs", "run",
             "didn't the children sleep?", "my mother's mother gave me an apple", ""]
CASES = {"second": (100, 500, 510, 1000, 1500, 2000, 2500), "poc": (500, 1000, 1500, 2500)}
REAL = G.Tongues.step
theirs: dict = {}


class Replaces(Draws):
    def choice(self, n, size=None, replace=True, p=None):
        if p is None and size is not None and not isinstance(size, int):
            size, p = None, size
        if not replace:                                      # (two different ones)
            i, j = self.below(n), self.below(n - 1)
            return i, j + (j >= i)
        return Draws.choice(self, n, p)


class Ordered(set):
    def __iter__(self):
        return iter(sorted(set.__iter__(self)))


def text(a) -> str:
    return a


def dump(t, comm) -> dict:
    def said(r):
        return f"word {r['m']} {r['root']}" if r["k"] == "word" else S.describe(r)

    comms = [[t.c_species[c], t.c_parent[c], t.c_born[c], t.c_died[c], t.c_lang[c], t.c_head[c], int(t.c_cells[c]),
              float(t.c_area[c]), float(t.c_speakers[c])] for c in range(len(t.c_species))]
    languages = [[t.l_name[i], t.l_parent[i], t.l_born[i], t.l_died[i], t.l_species[i], float(t.l_speakers[i]),
                  t.l_anchor[i], t.l_found[i]] for i in range(len(t.l_name))]
    names = [[t.n_form[n], t.n_meaning[n], t.n_given[n], t.n_lang[n], t.n_original[n], t.n_dormant[n], t.n_found[n]]
             for n in range(len(t.n_form))]
    return js({
        "next": [t.next_root, t.next_change, t.next_loan],
        "comm": comm.ravel().tolist(), "comms": comms,
        "lex": {str(c): v for c, v in t.lex.items()},
        "roots": {str(c): v.tolist() for c, v in t.roots.items()},
        "loan": {str(c): v.tolist() for c, v in t.loan.items()},
        "adopted": {str(c): sorted(v) for c, v in t.adopted.items()},
        "reach": {str(c): float(v.get("reach", -1.0)) for c, v in t.traits.items()},
        "changes": [[x, c["born"], c["origin"], said(c["rule"])] for x, c in sorted(t.changes.items())],
        "change_log": [list(r) for r in t.change_log],
        "history": [[t.h_prev[i], t.h_change[i], t.h_year[i]] for i in range(len(t.h_prev))],
        "rules": sorted(t.rules),
        "languages": languages,
        "snapshot": [[l, v[0], v[1].tolist(), v[2].tolist()] for l, v in sorted(t.l_snapshot.items())],
        "born": [[l, v] for l, v in sorted(t.l_origin.items())],
        "name_of": t.name_of.ravel().tolist(), "names": names,
        "loan_log": [list(r) for r in t.loan_log],
    })


def capture(sim, t, args):
    year, pop, comm = args
    if t is not sim.tongues:
        return None
    state = t.state()
    for key in ("lex", "l_origin"):
        state[key] = {c: v.decode("latin-1") for c, v in state[key].items()}
    for key in ("n_form", "n_original"):
        state[key] = [v.decode("latin-1") for v in state[key]]
    state["l_snapshot"] = {l: (v[0].decode("latin-1"), v[1], v[2]) for l, v in state["l_snapshot"].items()}
    given = {"year": year, "land": js(sim.land), "pop": pop.ravel().tolist(), "comm": comm.ravel().tolist(),
             "state": js(state),
             "sentences": SENTENCES}

    # the same year again from the same state, drawing the stream Rust draws; then everything is put back
    keep, rows, rng, real_default = t.state(), t._rows_cache, G.rng, np.random.default_rng
    typical = [(f, f._table) for f in t.foundations]
    G.rng = SimpleNamespace(generator=lambda *a: Replaces(*a), uniform=rng.uniform)
    G.set = Ordered
    S.set = Ordered
    np.random.default_rng = lambda *_: Draws(0, "typical", 0)
    for f in t.foundations:
        f._table = None
    trial = comm.copy()
    REAL(t, year, pop, trial)
    out = dump(t, trial)
    lang = max((i for i in range(len(t.l_name)) if t.l_died[i] < 0), default=0)
    out["asked"] = js([t.name_word(lang, "fire"), t.name_compound(lang, "big", "mountain"),
                       list(t.person_name(lang, "sun", "stone", 0.3, 0.7)),
                       list(t.person_name(lang, "moon", "horn", 0.9, 0.2))])
    names = Namer(t.seed)
    names.bind(t, trial)
    named = []
    for k, row in enumerate(range(0, trial.shape[1], 97)):
        lid = names.language(k % trial.shape[0], row)
        named.append([lid, list(names.person(lid, "realms.ruler_name", year, k)), names.short(lid, "stone"),
                      names.compose(lid, "red", "river"), names.language_name(lid) or "",
                      t.family(lid) if lid >= 0 else lid])
    out["named"] = js(named)
    count, words = len(t.l_name), []
    wider = X.Wider(t)
    plain, X.rng = X.rng, SimpleNamespace(generator=Stream, uniform=plain_uniform)
    for lid in range(0, count, -(-count // 8)):
        said = wider.lexicon(lid)
        words.append([lid, [[said[m][0], said[m][1]] for m in V.WIDER]])
    X.rng = plain
    out["wider"] = js(words)
    X.rng = SimpleNamespace(generator=Stream, uniform=plain_uniform)
    grammars = []
    t._wider = None
    for lid in range(count):
        g = grammar.Speech(t, lid)
        said = lambda s: [s["text"], s["words"], s["gloss"]]
        tried = []
        for text in SENTENCES:
            try:
                tried.append(said(g.say(grammar.parse(text))))
            except ValueError as e:
                tried.append(str(e))
        grammars.append([[g.traits[f] for f in grammar.FIELDS], g.traits["adjective_last"],
                         [g.markers[r] for r in grammar.ROLES], g.describe(),
                         [said(s) for _, s in grammar.sayings(g)], tried])
    t._wider = None
    X.rng = plain
    out["grammar"] = js(grammars)
    theirs[year] = out
    t.load(keep)
    t._rows_cache = rows
    G.rng, np.random.default_rng = rng, real_default
    del G.set, S.set
    for f, table in typical:
        f._table = table
        if table is None:
            f._table = None
    return given


def results(sim, t, args):
    return theirs[args[0]]


def report(at, given, out):
    state = given["state"]
    print(f"  {at}: {len(state['lex'])} communities, {sum(d < 0 for d in state['l_died'])} living languages,"
          f" {len(state['n_form'])} names; {len(out['change_log']) - len(state['change_log'])} new sound changes,"
          f" {len(out['loan_log']) - len(state['loan_log'])} loans, {len(out['names']) - len(state['n_form'])} new names")


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], CASES, None, "tongues", G.Tongues, "step", capture, results, report))
