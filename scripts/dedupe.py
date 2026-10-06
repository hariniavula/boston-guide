#!/usr/bin/env python3
"""Find likely duplicate records, or check whether a name is already known.

Usage:
  python scripts/dedupe.py                 # report likely duplicate pairs among records
  python scripts/dedupe.py --check "Name"  # is this name already in places, queue or rejected?
"""
import argparse
import math
import sys

from rapidfuzz import fuzz

from common import CANDIDATES, REJECTED, load_records, read_jsonl

NAME_THRESHOLD = 88      # token_sort_ratio, 0-100
MAX_DISTANCE_M = 300     # same-name records farther apart than this are treated as branches


def norm(name: str) -> str:
    n = name.lower().replace("&", "and")
    for word in ("the ", "boston ", "cafe ", "café "):
        n = n.replace(word, " ")
    return " ".join(n.split())


def distance_m(a: dict, b: dict) -> float | None:
    if None in (a.get("lat"), a.get("lng"), b.get("lat"), b.get("lng")):
        return None
    r = 6371000
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp, dl = p2 - p1, math.radians(b["lng"] - a["lng"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def check_name(name: str) -> int:
    pools = [("place", [r for _, r in load_records()]),
             ("candidate", read_jsonl(CANDIDATES)),
             ("rejected", read_jsonl(REJECTED))]
    hits = 0
    for label, rows in pools:
        for row in rows:
            score = fuzz.token_sort_ratio(norm(name), norm(row["name"]))
            if score >= NAME_THRESHOLD - 8:
                extra = row.get("id") or row.get("reason") or row.get("area_hint") or ""
                print(f"{label:9} {score:5.1f}  {row['name']}  ({extra})")
                hits += 1
    if not hits:
        print("no matches: new")
    return 0


def report() -> int:
    recs = [r for _, r in load_records()]
    pairs = 0
    for i, a in enumerate(recs):
        for b in recs[i + 1:]:
            score = fuzz.token_sort_ratio(norm(a["name"]), norm(b["name"]))
            if score < NAME_THRESHOLD:
                continue
            d = distance_m(a, b)
            if d is not None and d > MAX_DISTANCE_M:
                continue
            if d is None and a["area"] != b["area"]:
                continue
            pairs += 1
            dist = f"{d:.0f} m" if d is not None else "no coords, same area"
            print(f"{score:5.1f}  {a['id']}  <->  {b['id']}  ({dist})")
    print(f"\n{pairs} likely duplicate pair(s) among {len(recs)} records")
    return 1 if pairs else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", metavar="NAME")
    args = ap.parse_args()
    sys.exit(check_name(args.check) if args.check else report())
