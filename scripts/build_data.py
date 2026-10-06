#!/usr/bin/env python3
"""Compile data/ into the site's data files. Only 'active' records are published.

Outputs (never edit by hand):
  site/src/data/places.json       all published places + events (internal fields removed)
  site/src/data/places.geojson    points for the map
  site/src/data/collections.json  themed collections (only published items)
  site/src/data/taxonomy.json     copy of the taxonomy for filters
"""
import sys
from datetime import date

from common import (COLLECTIONS_DIR, SITE_DATA, TAXONOMY, load_json, load_records,
                    write_json)
from validate import main as validate_main

PRIVATE_FIELDS = {"notes_internal", "confidence"}


def main() -> int:
    if validate_main([]) != 0:
        print("\nBuild stopped: fix validation errors first.")
        return 1

    published = []
    for path, rec in load_records():
        if rec["status"] != "active":
            continue
        out = {k: v for k, v in rec.items() if k not in PRIVATE_FIELDS}
        out["kind"] = "event" if path.parent.name == "events" else "place"
        published.append(out)
    published.sort(key=lambda r: r["name"].lower())
    ids = {r["id"] for r in published}

    features = [{
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [r["lng"], r["lat"]]},
        "properties": {"id": r["id"], "name": r["name"], "category": r["category"],
                       "area": r["area"], "price_level": r["price_level"]},
    } for r in published if r["lat"] is not None]

    collections = []
    for path in sorted(COLLECTIONS_DIR.glob("*.json")):
        c = load_json(path)
        c["items"] = [i for i in c["items"] if i in ids]
        collections.append(c)

    write_json(SITE_DATA / "places.json",
               {"generated": date.today().isoformat(), "count": len(published), "places": published})
    write_json(SITE_DATA / "places.geojson", {"type": "FeatureCollection", "features": features})
    write_json(SITE_DATA / "collections.json", collections)
    write_json(SITE_DATA / "taxonomy.json", load_json(TAXONOMY))
    print(f"\nBuilt {len(published)} places ({len(features)} on map), {len(collections)} collections "
          f"-> {SITE_DATA.relative_to(SITE_DATA.parents[2])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
