"""Check: can the language family tree be recovered from the words?

For each family, the living languages' distances are 1 − the share of meanings they express with an inherited word
of one root (the `shared` of `Tongues.compare`: loans do not count). UPGMA builds a rooted tree from them, and the
score is the share of the true tree's splits (groups of living languages that descend from one language, more than
one and fewer than all) that the built tree also has. The same score for the built tree with the languages'
labels shuffled is the baseline: what a tree that knows nothing would get.

Exact splits are a strict test in a family of hundreds of languages (one misplaced language spoils every split
above it), so a gentler one is reported too: for sampled triples of languages that the true tree resolves (two
of them share a forebear the third does not), how often the built tree pairs the same two (chance: 1/3).
"""
from __future__ import annotations

import numpy as np


def shared_distances(tongues, languages: list[int], count_loans: bool = False) -> np.ndarray:
    """1 − shared roots between each pair of languages (inherited only, unless `count_loans`)."""
    lex = [tongues._language_lexicon(l) for l in languages]
    roots = np.stack([x[1] for x in lex])
    loans = np.stack([x[2] for x in lex])
    n = len(languages)
    d = np.zeros((n, n))
    for i in range(n):
        same = roots[i] == roots
        if not count_loans:
            same &= loans[i] == loans
        d[i] = 1.0 - same.mean(axis=1)
    return d


def upgma(d: np.ndarray) -> list[frozenset]:
    """The clusters (sets of leaf indices) UPGMA forms, from pairs up to the whole; ties go to the lowest index."""
    n = d.shape[0]
    d = d.astype(float).copy()
    np.fill_diagonal(d, np.inf)
    members = {i: frozenset([i]) for i in range(n)}
    size = {i: 1 for i in range(n)}
    active = list(range(n))
    out = []
    while len(active) > 1:
        sub = d[np.ix_(active, active)]
        k = int(np.argmin(sub))
        a, b = active[k // len(active)], active[k % len(active)]
        merged = members[a] | members[b]
        out.append(merged)
        # the new cluster takes a's slot; distances are size-weighted means
        for c in active:
            if c not in (a, b):
                d[a, c] = d[c, a] = (d[a, c] * size[a] + d[b, c] * size[b]) / (size[a] + size[b])
        members[a], size[a] = merged, size[a] + size[b]
        active.remove(b)
    return out


def true_clusters(tongues, languages: list[int]) -> set[frozenset]:
    """Groups of the given languages that descend from one language of the true tree (dead ancestors included)."""
    index = {l: i for i, l in enumerate(languages)}
    groups: dict[int, set] = {}
    for l in languages:
        x = l
        while x >= 0:
            groups.setdefault(x, set()).add(index[l])
            x = tongues.l_parent[x]
    return {frozenset(g) for g in groups.values()}


def _nontrivial(clusters, n) -> set[frozenset]:
    return {c for c in clusters if 1 < len(c) < n}


def _pairing(clusters: list[frozenset], n: int) -> np.ndarray:
    """For each pair of leaves, the size of the smallest cluster holding both (n if none)."""
    out = np.full((n, n), n, np.int64)
    for c in sorted(clusters, key=len, reverse=True):
        idx = np.fromiter(c, np.int64)
        out[np.ix_(idx, idx)] = len(c)
    return out


def _triplets(truth: np.ndarray, built: np.ndarray, g, samples: int) -> tuple[int, int]:
    """(resolved by the truth, of those paired alike by the built tree) over sampled triples."""
    n = truth.shape[0]
    t = g.integers(0, n, size=(samples, 3))
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 0] != t[:, 2]) & (t[:, 1] != t[:, 2])]
    def closest(m):
        ab, ac, bc = m[t[:, 0], t[:, 1]], m[t[:, 0], t[:, 2]], m[t[:, 1], t[:, 2]]
        least = np.minimum(np.minimum(ab, ac), bc)
        unique = ((ab == least).astype(int) + (ac == least) + (bc == least)) == 1
        return np.where(ab == least, 0, np.where(ac == least, 1, 2)), unique
    want, resolved = closest(truth)
    got, _ = closest(built)
    return int(resolved.sum()), int((resolved & (want == got)).sum())


def tree_recovery(tongues, shuffles: int = 50, seed: int = 0, count_loans: bool = False,
                  triples: int = 4000) -> dict:
    """Share of true splits recovered by UPGMA among the living languages of each family, and the same with
    shuffled labels (mean over `shuffles`); likewise the share of resolved triples paired alike (`triplets`,
    `triplets_shuffled`; about `triples` sampled per family). Families with fewer than three living languages have
    no splits to recover and are left out. Totals pool all families' splits (and triples)."""
    living = [l for l in range(len(tongues.l_name)) if tongues.l_died[l] < 0]
    by_family: dict[int, list[int]] = {}
    for l in living:
        by_family.setdefault(tongues.family(l), []).append(l)
    g = np.random.default_rng(seed)
    families, total, hit, hit_shuffled = [], 0, 0, 0.0
    tri_total, tri_hit, tri_shuffled = 0, 0, 0
    for fam in sorted(by_family):
        langs = sorted(by_family[fam])
        n = len(langs)
        if n < 3:
            continue
        truth = _nontrivial(true_clusters(tongues, langs), n)
        if not truth:
            continue
        merged = upgma(shared_distances(tongues, langs, count_loans))
        built = _nontrivial(merged, n)
        found = len(truth & built)
        chance = 0.0
        for _ in range(shuffles):
            perm = g.permutation(n)
            chance += len(truth & {frozenset(int(perm[i]) for i in c) for c in built})
        chance /= shuffles
        true_pairing, built_pairing = _pairing(list(truth), n), _pairing(merged, n)
        perm = g.permutation(n)
        resolved, alike = _triplets(true_pairing, built_pairing, np.random.default_rng(seed + fam), triples)
        _, alike_shuffled = _triplets(true_pairing, built_pairing[np.ix_(perm, perm)],
                                      np.random.default_rng(seed + fam), triples)
        tri_total, tri_hit, tri_shuffled = tri_total + resolved, tri_hit + alike, tri_shuffled + alike_shuffled
        families.append({"family": fam, "name": tongues.l_name[fam], "languages": n, "splits": len(truth),
                         "recovered": round(found / len(truth), 3), "shuffled": round(chance / len(truth), 3),
                         "triplets": round(alike / resolved, 3) if resolved else None,
                         "triplets_shuffled": round(alike_shuffled / resolved, 3) if resolved else None})
        total += len(truth)
        hit += found
        hit_shuffled += chance
    return {"recovered": round(hit / total, 3) if total else None,
            "shuffled": round(hit_shuffled / total, 3) if total else None,
            "splits": total,
            "triplets": round(tri_hit / tri_total, 3) if tri_total else None,
            "triplets_shuffled": round(tri_shuffled / tri_total, 3) if tri_total else None,
            "families": families}
