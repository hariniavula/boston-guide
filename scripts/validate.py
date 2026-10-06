#!/usr/bin/env python3
"""Validate place/event records, collections and queue files.

Usage: python scripts/validate.py [record.json ...]
With no arguments, validates everything. Exits 1 if any ERROR is found (warnings don't fail).
"""
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from jsonschema import Draft202012Validator

from common import (CANDIDATES, COLLECTIONS_DIR, REJECTED, SCHEMA, load_json,
                    load_records, load_taxonomy, read_jsonl)

BANNED_PHRASES = ["nestled", "hidden oasis", "must-visit", "must visit", "vibrant",
                  "something for everyone"]
DESC_MIN, DESC_MAX = 40, 120


def domain(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def check_record(path: Path, rec: dict, tax: dict, validator) -> tuple[list, list]:
    errors, warnings = [], []
    for e in validator.iter_errors(rec):
        loc = "/".join(str(p) for p in e.absolute_path) or "(root)"
        errors.append(f"schema {loc}: {e.message}")
    if errors:
        return errors, warnings

    if rec["id"] != path.stem:
        errors.append(f"id '{rec['id']}' does not match filename '{path.stem}'")
    if rec["category"] not in tax["categories"]:
        errors.append(f"unknown category '{rec['category']}'")
    for t in rec["themes"]:
        if t not in tax["themes"]:
            errors.append(f"unknown theme '{t}' (add it to taxonomy.json first)")
    area = tax["areas_by_slug"].get(rec["area"])
    if not area:
        errors.append(f"unknown area '{rec['area']}'")
    for s in rec["sources"]:
        if s["kind"] not in tax["source_kinds"]:
            errors.append(f"unknown source kind '{s['kind']}'")
        if s["accessed"] > date.today().isoformat():
            errors.append(f"source accessed date {s['accessed']} is in the future")

    # Coordinates
    lat, lng = rec["lat"], rec["lng"]
    if (lat is None) != (lng is None):
        errors.append("lat and lng must both be set or both be null")
    elif lat is not None and area:
        box = tax["area_groups"][area["group"]]
        if not (box["lat"][0] <= lat <= box["lat"][1] and box["lng"][0] <= lng <= box["lng"][1]):
            errors.append(f"coordinates ({lat}, {lng}) outside the '{area['group']}' bounding box")

    # Price consistency
    if rec["is_free"] is True and rec["price_level"] not in (0, None):
        errors.append("is_free is true but price_level is not 0")
    if rec["price_level"] == 0 and rec["is_free"] is False:
        errors.append("price_level is 0 but is_free is false")

    # Publishing requirements
    if rec["status"] == "active":
        domains = {domain(s["url"]) for s in rec["sources"]}
        if len(domains) < 2:
            errors.append("active records need sources from at least 2 different domains")
        if rec["confidence"] == "low":
            errors.append("confidence 'low' cannot be active; set status to 'unverified'")
        if not rec["description"]:
            errors.append("active records need a description")
        if rec["last_verified"] is None:
            errors.append("active records need last_verified")
        if lat is None:
            warnings.append("no coordinates yet (run geocode.py)")
    if rec["last_verified"] and rec["last_verified"] > date.today().isoformat():
        errors.append("last_verified is in the future")

    # Writing checks
    desc = rec["description"] or ""
    if desc:
        n = len(desc.split())
        if not DESC_MIN <= n <= DESC_MAX:
            errors.append(f"description is {n} words (must be {DESC_MIN}-{DESC_MAX})")
    public_text = " ".join([desc, *rec["tips"]]).lower()
    for phrase in BANNED_PHRASES:
        if phrase in public_text:
            errors.append(f"banned phrase in public text: '{phrase}'")
    if re.search(r"\b(recently|this year|last year|next year)\b", public_text):
        warnings.append("relative date wording in public text; use absolute dates")

    # Events
    if path.parent.name == "events":
        for f in ("start_date", "recurrence"):
            if f not in rec:
                errors.append(f"events need '{f}'")
        if "end_date" in rec and "start_date" in rec and rec["end_date"] < rec["start_date"]:
            errors.append("end_date is before start_date")
    return errors, warnings


def check_collections(records_by_id: dict, tax: dict) -> list:
    errors = []
    for path in sorted(COLLECTIONS_DIR.glob("*.json")):
        c = load_json(path)
        for f in ("id", "title", "intro", "criteria", "items"):
            if f not in c:
                errors.append(f"{path.name}: missing '{f}'")
        if c.get("id") != path.stem:
            errors.append(f"{path.name}: id does not match filename")
        theme = c.get("id")
        if theme not in tax["themes"]:
            errors.append(f"{path.name}: collection id must be a theme from taxonomy.json")
        for slug in c.get("items", []):
            rec = records_by_id.get(slug)
            if rec is None:
                errors.append(f"{path.name}: unknown item '{slug}'")
            elif theme not in rec["themes"]:
                errors.append(f"{path.name}: '{slug}' does not have theme '{theme}'")
            elif rec["status"] != "active":
                errors.append(f"{path.name}: '{slug}' is not active")
    return errors


def check_queue() -> list:
    errors = []
    for path, required in ((CANDIDATES, ("name", "found_via", "added")),
                           (REJECTED, ("name", "reason", "date"))):
        try:
            rows = read_jsonl(path)
        except ValueError as e:
            errors.append(f"{path.name}: invalid JSON line ({e})")
            continue
        for i, row in enumerate(rows, 1):
            missing = [f for f in required if f not in row]
            if missing:
                errors.append(f"{path.name} line {i}: missing {missing}")
    return errors


def main(argv: list[str]) -> int:
    tax = load_taxonomy()
    validator = Draft202012Validator(load_json(SCHEMA))
    all_records = load_records()
    if argv:
        targets = [(Path(a).resolve(), load_json(Path(a))) for a in argv]
    else:
        targets = all_records

    n_err = n_warn = 0
    for path, rec in targets:
        errors, warnings = check_record(path, rec, tax, validator)
        for e in errors:
            print(f"ERROR   {path.name}: {e}")
        for w in warnings:
            print(f"warning {path.name}: {w}")
        n_err += len(errors)
        n_warn += len(warnings)

    seen = {}
    for path, rec in all_records:
        rid = rec.get("id")
        if rid in seen:
            print(f"ERROR   duplicate id '{rid}' in {seen[rid].name} and {path.name}")
            n_err += 1
        seen[rid] = path

    if not argv:
        for e in check_collections({r["id"]: r for _, r in all_records if "id" in r}, tax) + check_queue():
            print(f"ERROR   {e}")
            n_err += 1

    print(f"\n{len(targets)} record(s) checked: {n_err} error(s), {n_warn} warning(s)")
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
