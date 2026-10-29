#!/usr/bin/env python3
"""Load, check and save places in data/places.json.

Run directly to check the whole file:  python3 validate.py
"""
import json
import re
import sys
from pathlib import Path

PLACES_FILE = Path(__file__).parent / "data" / "places.json"

CATEGORIES = ["restaurant", "cafe", "dessert", "bar", "museum", "attraction", "park",
              "photo-spot", "historic-site", "shopping", "entertainment", "activity"]
PRICES = ["free", "$", "$$", "$$$"]
# Rough box around Boston + day-trip range (Cape Cod to southern NH)
LAT_RANGE, LNG_RANGE = (41.2, 43.2), (-72.0, -69.8)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("'", "")).strip("-")


def load_places() -> list:
    with open(PLACES_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_places(places: list) -> None:
    with open(PLACES_FILE, "w", encoding="utf-8") as f:
        json.dump(places, f, indent=2, ensure_ascii=False)
        f.write("\n")


def check_place(p: dict) -> list:
    """Return a list of problems with one place (empty list = OK)."""
    errors = []
    for field in ("id", "name", "category", "area", "lat", "lng", "price", "description"):
        if p.get(field) in (None, ""):
            errors.append(f"missing {field}")
    if p.get("category") and p["category"] not in CATEGORIES:
        errors.append(f"category must be one of: {', '.join(CATEGORIES)}")
    if p.get("price") and p["price"] not in PRICES:
        errors.append(f"price must be one of: {', '.join(PRICES)}")
    try:
        lat, lng = float(p["lat"]), float(p["lng"])
        if not (LAT_RANGE[0] <= lat <= LAT_RANGE[1] and LNG_RANGE[0] <= lng <= LNG_RANGE[1]):
            errors.append("coordinates are outside the Boston area")
    except (KeyError, TypeError, ValueError):
        errors.append("lat and lng must be numbers")
    if not isinstance(p.get("tags", []), list):
        errors.append("tags must be a list")
    if p.get("website") and not str(p["website"]).startswith(("http://", "https://")):
        errors.append("website must start with http:// or https://")
    return errors


def main() -> int:
    places = load_places()
    problems, seen = 0, set()
    for p in places:
        label = p.get("id") or p.get("name") or "?"
        for e in check_place(p):
            print(f"{label}: {e}")
            problems += 1
        if p.get("id") in seen:
            print(f"{label}: duplicate id")
            problems += 1
        seen.add(p.get("id"))
    unverified = sum(not p.get("verified") for p in places)
    print(f"{len(places)} places, {problems} problem(s), {unverified} not yet verified")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
