"""Shared paths and helpers for the Boston Guide scripts."""
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PLACES_DIR = DATA / "places"
EVENTS_DIR = DATA / "events"
COLLECTIONS_DIR = DATA / "collections"
QUEUE_DIR = DATA / "queue"
CANDIDATES = QUEUE_DIR / "candidates.jsonl"
REJECTED = QUEUE_DIR / "rejected.jsonl"
GEOCODE_CACHE = DATA / "cache" / "geocode.json"
SCHEMA = DATA / "schema" / "place.schema.json"
TAXONOMY = DATA / "taxonomy.json"
SITE_DATA = ROOT / "site" / "src" / "data"


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = text.lower().replace("&", " and ").replace("'", "")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def load_taxonomy() -> dict:
    tax = load_json(TAXONOMY)
    tax["areas_by_slug"] = {a["slug"]: a for a in tax["areas"]}
    return tax


def record_files(dirs=(PLACES_DIR, EVENTS_DIR)):
    for d in dirs:
        yield from sorted(d.glob("*.json"))


def load_records(dirs=(PLACES_DIR, EVENTS_DIR)):
    return [(p, load_json(p)) for p in record_files(dirs)]


def read_jsonl(path: Path):
    if not path.exists():
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows
