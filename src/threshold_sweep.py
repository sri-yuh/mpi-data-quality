"""
Threshold tuning experiment: how precision / recall change with the AUTO_MERGE threshold.
Uses the scored pairs from the last pipeline run (engine only, no steward review).

Run:  python src/threshold_sweep.py --dataset synthea
"""
import argparse
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TRUTH = {"synthetic": "ground_truth.csv", "synthea": "synthea_ground_truth.csv", "febrl": "febrl_ground_truth.csv"}


class UF:
    def __init__(self): self.p = {}
    def f(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]; x = self.p[x]
        return x
    def u(self, a, b): self.p[self.f(a)] = self.f(b)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dataset", default="synthetic")
    ds = ap.parse_args().dataset
    pairs = pd.read_csv(ROOT / "powerbi" / "data" / ds / "fact_match_pair.csv")
    truth = pd.read_csv(ROOT / "data" / TRUTH[ds], dtype=str).set_index("source_record_id")["true_person_id"].to_dict()
    groups = defaultdict(list)
    for r, p in truth.items():
        groups[p].append(r)
    T = {tuple(sorted(x)) for g in groups.values() for x in combinations(g, 2)}
    rows = []
    for th in range(40, 96, 5):
        uf = UF()
        for a, b in pairs.loc[pairs.total_score >= th, ["record_id_a", "record_id_b"]].itertuples(index=False):
            uf.u(a, b)
        cl = defaultdict(list)
        for r in truth:
            cl[uf.f(r)].append(r)
        P = {tuple(sorted(x)) for g in cl.values() for x in combinations(g, 2)}
        tp = len(T & P)
        rows.append({"auto_merge_threshold": th, "precision": round(tp / len(P), 4) if P else 1.0,
                     "recall": round(tp / len(T), 4), "false_merge_links": len(P - T)})
    df = pd.DataFrame(rows)
    out = ROOT / "output" / f"threshold_sweep_{ds}.csv"
    df.to_csv(out, index=False)
    print(df.to_string(index=False)); print(f"-> {out}")


if __name__ == "__main__":
    main()
