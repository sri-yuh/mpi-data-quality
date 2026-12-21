"""
MPI store: clustering, merge, unmerge and audit trail.

- Clusters are built from AUTO_MERGE pairs using union-find (transitive linking).
- merge()   : link two MPI IDs (e.g. after a data steward approves a review pair).
- unmerge() : split a wrongly linked source record into its own new MPI ID.
Every action rebuilds the affected golden records and writes an audit row.
Nothing is deleted: the previous MPI ID is always kept in the audit log.
"""
from __future__ import annotations
from datetime import datetime
from survivorship import build_golden_record


class UnionFind:
    def __init__(self, items):
        self.parent = {i: i for i in items}

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


class MPIStore:
    def __init__(self, records: dict[str, dict], run_ts: datetime):
        self.records = records
        self.crosswalk: dict[str, str] = {}
        self.golden: dict[str, dict] = {}
        self.audit: list[dict] = []
        self.run_ts = run_ts
        self._next = 1

    def _new_id(self) -> str:
        mid = f"MPI{self._next:07d}"
        self._next += 1
        return mid

    def _log(self, action, mpi_id, rec_id, prev, by, reason):
        self.audit.append({"audit_id": len(self.audit) + 1, "action": action, "mpi_id": mpi_id,
                           "source_record_id": rec_id, "previous_mpi_id": prev, "performed_by": by,
                           "performed_at": self.run_ts.isoformat(timespec="seconds"), "reason": reason})

    def members(self, mpi_id: str) -> list[str]:
        return sorted(r for r, m in self.crosswalk.items() if m == mpi_id)

    def _rebuild(self, mpi_id: str):
        ids = self.members(mpi_id)
        if ids:
            self.golden[mpi_id] = build_golden_record(mpi_id, [self.records[i] for i in ids])
        else:
            self.golden.pop(mpi_id, None)

    def build_from_pairs(self, auto_pairs: list[tuple[str, str]]):
        uf = UnionFind(self.records.keys())
        for a, b in auto_pairs:
            uf.union(a, b)
        roots: dict[str, str] = {}
        for rid in sorted(self.records):
            root = uf.find(rid)
            if root not in roots:
                roots[root] = self._new_id()
            self.crosswalk[rid] = roots[root]
        for mid in sorted(set(self.crosswalk.values())):
            self._rebuild(mid)
            n = len(self.members(mid))
            if n > 1:
                for rid in self.members(mid):
                    self._log("MERGE", mid, rid, None, "mpi_engine", f"Auto-merge cluster of {n} records (score >= threshold)")

    def merge(self, mpi_keep: str, mpi_retire: str, by: str, reason: str):
        if mpi_keep == mpi_retire:
            return
        for rid in self.members(mpi_retire):
            self.crosswalk[rid] = mpi_keep
            self._log("MERGE", mpi_keep, rid, mpi_retire, by, reason)
        self.golden.pop(mpi_retire, None)
        self._rebuild(mpi_keep)

    def unmerge(self, source_record_id: str, by: str, reason: str) -> str:
        old = self.crosswalk[source_record_id]
        if len(self.members(old)) == 1:
            raise ValueError(f"{source_record_id} is already the only record in {old}")
        new = self._new_id()
        self.crosswalk[source_record_id] = new
        self._log("UNMERGE", new, source_record_id, old, by, reason)
        self._rebuild(old)
        self._rebuild(new)
        return new
