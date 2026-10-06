#!/usr/bin/env python3
"""Coverage report: totals, status counts, and the category x area-group matrix.

Usage: python scripts/stats.py [--gaps N]   (lists the N emptiest category x area cells)
"""
import argparse
from collections import Counter

from common import CANDIDATES, REJECTED, load_records, load_taxonomy, read_jsonl


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gaps", type=int, default=15)
    args = ap.parse_args()

    tax = load_taxonomy()
    recs = [r for _, r in load_records()]
    active = [r for r in recs if r["status"] == "active"]
    groups = list(tax["area_groups"])

    print(f"Records: {len(recs)}  (active {len(active)})")
    print("Status:     " + ", ".join(f"{k} {v}" for k, v in Counter(r["status"] for r in recs).items()))
    print("Confidence: " + ", ".join(f"{k} {v}" for k, v in Counter(r["confidence"] for r in recs).items()))
    print(f"Queue: {len(read_jsonl(CANDIDATES))} candidates, {len(read_jsonl(REJECTED))} rejected")
    print(f"Missing coords: {sum(r['lat'] is None for r in active)}  "
          f"missing hours: {sum(r['hours_text'] is None for r in active)}\n")

    matrix = Counter((r["category"], tax["areas_by_slug"][r["area"]]["group"]) for r in active)
    width = max(len(c) for c in tax["categories"])
    print(f"{'category':<{width}}  " + "  ".join(f"{g:>8}" for g in groups) + "     total")
    for c in tax["categories"]:
        row = [matrix[(c, g)] for g in groups]
        print(f"{c:<{width}}  " + "  ".join(f"{n:>8}" for n in row) + f"  {sum(row):>8}")

    themes = Counter(t for r in active for t in r["themes"]).most_common()
    print("\nThemes: " + (", ".join(f"{t} {n}" for t, n in themes) or "none"))

    per_area = Counter((r["category"], r["area"]) for r in active)
    cells = [(per_area[(c, a)], c, a) for c in tax["categories"] if c != "day-trip-destination"
             for a in tax["areas_by_slug"] if tax["areas_by_slug"][a]["group"] != "day-trip"]
    cells.sort()
    print(f"\nEmptiest {args.gaps} category x area cells (Boston + nearby):")
    for n, c, a in cells[:args.gaps]:
        print(f"  {n:>3}  {c} in {a}")


if __name__ == "__main__":
    main()
