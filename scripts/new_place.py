#!/usr/bin/env python3
"""Create a stub place record (status 'unverified') ready to be filled in.

Usage: python scripts/new_place.py "Name" --area beacon-hill --category cafe [--event]
Prints the path of the new file.
"""
import argparse
import sys

from common import EVENTS_DIR, PLACES_DIR, load_taxonomy, slugify, write_json


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--area", required=True)
    ap.add_argument("--category", required=True)
    ap.add_argument("--event", action="store_true", help="create an event record")
    args = ap.parse_args()

    tax = load_taxonomy()
    if args.area not in tax["areas_by_slug"]:
        sys.exit(f"unknown area '{args.area}'. Options: {', '.join(tax['areas_by_slug'])}")
    if args.category not in tax["categories"]:
        sys.exit(f"unknown category '{args.category}'. Options: {', '.join(tax['categories'])}")

    slug = f"{slugify(args.name)}-{args.area}"
    if slugify(args.name).endswith(args.area):
        slug = slugify(args.name)
    folder = EVENTS_DIR if args.event else PLACES_DIR
    path = folder / f"{slug}.json"
    if path.exists():
        sys.exit(f"already exists: {path}")

    area = tax["areas_by_slug"][args.area]
    rec = {
        "id": slug, "name": args.name, "category": args.category, "tags": [], "themes": [],
        "area": args.area, "town": area["town"] or area["name"], "address": None,
        "lat": None, "lng": None, "nearest_transit": None,
        "price_level": None, "price_notes": None, "is_free": None,
        "hours_text": None, "website": None, "description": None, "tips": [],
        "sources": [], "status": "unverified", "confidence": "low",
        "last_verified": None, "notes_internal": None,
    }
    if args.event:
        rec.update({"start_date": "YYYY-MM-DD", "recurrence": "TODO"})
    write_json(path, rec)
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
