"""Annals: one append-only log of what happened to realms, rulers, faiths and settlements.

Each record is a plain dict (JSON-serialisable):
  {"id", "year", "kind", "realms": [realm ids], "rulers": [ruler ids], "faiths": [faith ids],
   "settlements": [settlement ids], "figures": {...}, "causes": [ids of earlier annals], "events": [ids in the
   events log], "why": [short plain tags]}
`causes` and `events` are the chain the chronicle and a place's story follow back. Records are never changed once
written. The kinds and their figures are listed in sim/chronicle.py, which turns them into sentences.
"""

from __future__ import annotations

import copy


class Annals:
    def __init__(self):
        self.log: list[dict] = []
        self._by: dict[str, dict[int, list[int]]] = {"realms": {}, "settlements": {}, "faiths": {}, "rulers": {}}

    def add(self, year: int, kind: str, *, realms=(), rulers=(), faiths=(), settlements=(), figures=None, causes=(),
            events=(), why=()) -> int:
        aid = len(self.log)
        record = {"id": aid, "year": int(year), "kind": kind,
                  "realms": [int(x) for x in realms], "rulers": [int(x) for x in rulers],
                  "faiths": [int(x) for x in faiths], "settlements": [int(x) for x in settlements],
                  "figures": dict(figures or {}), "causes": sorted({int(x) for x in causes if x is not None and x >= 0}),
                  "events": sorted({int(x) for x in events if x is not None and x >= 0}), "why": list(why)}
        self.log.append(record)
        self._index(record)
        return aid

    def _index(self, record: dict) -> None:
        for key, table in self._by.items():
            for x in record[key]:
                ids = table.setdefault(x, [])
                if not ids or ids[-1] != record["id"]:
                    ids.append(record["id"])

    def about(self, key: str, ident: int) -> list[dict]:
        """Every record naming this realm, settlement, faith or ruler (key: "realms", ...), in order."""
        return [self.log[i] for i in self._by[key].get(int(ident), [])]

    def last(self, key: str, ident: int, kinds=None) -> dict | None:
        for i in reversed(self._by[key].get(int(ident), [])):
            if kinds is None or self.log[i]["kind"] in kinds:
                return self.log[i]
        return None

    def chain(self, aid: int, depth: int = 6) -> list[dict]:
        """The record and the records it was caused by, breadth first, each once, nearest causes first."""
        seen, out, edge = {aid}, [self.log[aid]], [aid]
        for _ in range(depth):
            nxt = []
            for a in edge:
                for c in self.log[a]["causes"]:
                    if c not in seen and 0 <= c < len(self.log):
                        seen.add(c)
                        out.append(self.log[c])
                        nxt.append(c)
            edge = nxt
            if not edge:
                break
        return out

    def share(self, other: "Annals") -> None:
        """Take another history's log as this one's past (a fork): a list of its own, the records themselves
        shared, which is safe as records are never changed once written."""
        self.log = list(other.log)
        self._by = {key: {k: list(v) for k, v in table.items()} for key, table in other._by.items()}

    def truncate(self, n: int) -> None:
        """Forget every record from the n-th on (going back to a keyframe that kept only the log's length)."""
        if n > len(self.log):
            raise ValueError(f"the annals hold {len(self.log)} records, not the {n} this state needs")
        if n == len(self.log):
            return
        del self.log[n:]
        for table in self._by.values():
            for k in list(table):
                ids = table[k]
                while ids and ids[-1] >= n:
                    ids.pop()
                if not ids:
                    del table[k]

    def state(self) -> list[dict]:
        return copy.deepcopy(self.log)

    def load(self, log: list[dict]) -> None:
        self.log = copy.deepcopy(log)
        self._by = {key: {} for key in self._by}
        for record in self.log:
            self._index(record)
