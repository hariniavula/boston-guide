#!/usr/bin/env python3
"""Fill missing lat/lng from the address using OpenStreetMap Nominatim.

Follows the Nominatim usage policy: at most 1 request per second, an identifying
User-Agent, and every result cached in data/cache/geocode.json.

Usage: python scripts/geocode.py [--dry-run] [--limit N]
"""
import argparse
import sys
import time

import requests

from common import GEOCODE_CACHE, load_json, load_records, load_taxonomy, write_json

URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {"User-Agent": "UltimateBostonGuide/0.1 (student project; non-commercial)"}


def lookup(address: str, cache: dict, last_call: list) -> dict | None:
    if address in cache:
        return cache[address]
    wait = 1.1 - (time.monotonic() - last_call[0])
    if wait > 0:
        time.sleep(wait)
    resp = requests.get(URL, params={"q": address, "format": "jsonv2", "limit": 1,
                                     "countrycodes": "us"}, headers=HEADERS, timeout=20)
    last_call[0] = time.monotonic()
    resp.raise_for_status()
    results = resp.json()
    hit = {"lat": float(results[0]["lat"]), "lng": float(results[0]["lon"]),
           "display_name": results[0]["display_name"]} if results else None
    cache[address] = hit
    return hit


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    tax = load_taxonomy()
    cache = load_json(GEOCODE_CACHE) if GEOCODE_CACHE.exists() else {}
    last_call = [0.0]
    done = failed = 0
    try:
        for path, rec in load_records():
            if rec.get("lat") is not None or not rec.get("address"):
                continue
            if args.limit and done + failed >= args.limit:
                break
            hit = lookup(rec["address"], cache, last_call)
            box = tax["area_groups"][tax["areas_by_slug"][rec["area"]]["group"]]
            if not hit or not (box["lat"][0] <= hit["lat"] <= box["lat"][1]
                               and box["lng"][0] <= hit["lng"] <= box["lng"][1]):
                print(f"FAILED  {path.name}: {rec['address']}  -> {hit and hit['display_name']}")
                failed += 1
                continue
            print(f"ok      {path.name}: {hit['lat']:.5f}, {hit['lng']:.5f}")
            done += 1
            if not args.dry_run:
                rec["lat"], rec["lng"] = round(hit["lat"], 6), round(hit["lng"], 6)
                write_json(path, rec)
    finally:
        write_json(GEOCODE_CACHE, cache)
    print(f"\n{done} geocoded, {failed} failed (fix those addresses or add coordinates by hand)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
