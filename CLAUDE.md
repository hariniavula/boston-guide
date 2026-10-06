# CLAUDE.md — The Ultimate Boston Guide

Read fully before acting. Update **Current Status** at the end of every session.

## Overview
A large guide to Boston and nearby areas (Harini Avula, Northeastern final project). It covers
restaurants, cafes, museums, attractions, parks, photo spots, shopping, events, historical sites,
activities, hidden gems, and day trips. The AI agent (you) finds places, researches them in multiple
sources, and writes structured records. **Scale and accuracy together are the point.**

- **Deliverable:** a public static website with a filterable directory, an interactive map, themed
  collection pages, area pages, and a page per place. Stretch goal: a digital book/PDF made from the same data.
- **Target:** 1,500+ verified places (stretch: 3,000+). Accuracy beats volume.

## Architecture
```
discover → data/queue/candidates.jsonl → research → data/places/<slug>.json → build → site/ → deploy
```
- **One JSON file per place** is the source of truth. There is no database server.
- `scripts/build_data.py` compiles the records into `site/src/data/places.json` + `places.geojson`.
  Never edit the compiled output by hand.
- **Stack:** Python 3.11 scripts (`jsonschema`, `requests`, `rapidfuzz`); geocoding with OSM Nominatim
  (1 request/sec, cached); site built with Astro + Tailwind; map with Leaflet + OSM tiles + marker clustering;
  search with Pagefind; hosting on GitHub Pages or Netlify.

## Layout
```
data/schema/place.schema.json   data/taxonomy.json (categories, themes, areas)
data/places/<slug>.json         data/events/<slug>.json      data/collections/<id>.json
data/queue/candidates.jsonl     data/queue/rejected.jsonl    data/cache/geocode.json
scripts/  new_place.py validate.py dedupe.py geocode.py stats.py build_data.py
site/     Astro project          docs/  notes, report, accuracy log
```

## Place Record
```json
{
  "id": "tatte-bakery-beacon-hill", "name": "Tatte Bakery & Cafe",
  "category": "cafe", "tags": ["pastries", "outdoor-seating"], "themes": ["best-cafes"],
  "area": "beacon-hill", "town": "Boston", "address": "70 Charles St, Boston, MA 02114",
  "lat": 42.357, "lng": -71.0705, "nearest_transit": "Charles/MGH (Red Line)",
  "price_level": 2, "price_notes": "Pastries ~$4–7", "is_free": false,
  "hours_text": "Mon–Fri 7am–8pm", "website": "https://...",
  "description": "Original 40–120 words.", "tips": ["..."],
  "sources": [{"url": "https://...", "kind": "official", "accessed": "2026-10-06"}],
  "status": "active", "confidence": "high", "last_verified": "2026-10-06",
  "notes_internal": "Uncertainties go here, never in public fields."
}
```
- `id` = slug of name + area, and it must match the filename.
- **category** (exactly one): restaurant, cafe, bar, bakery-dessert, museum, attraction, park-nature,
  scenic-photo, shopping, market, historical-site, performing-arts-venue, activity, tour,
  library-bookstore, day-trip-destination.
- **themes** (zero or more): budget, best-picture-spots, hidden-gems, date-ideas, best-cafes, day-trips,
  rainy-day, family-friendly, student-favorites, late-night, seasonal, waterfront. Add new themes to `taxonomy.json` first.
- **price_level:** 0 free, 1 under $15, 2 $15–35, 3 $35–70, 4 $70+ (per person, or the adult ticket price).
- **status:** active | temporarily-closed | permanently-closed | unverified. The build only publishes `active`.
- **confidence:** high (official site + an independent source agree) / medium / low (low means `unverified`).
- Unknown values are `null`. Never guess.
- Events use the same fields plus `start_date`, `end_date`, and `recurrence`. Prefer recurring annual events.
- A collection is `{id, title, intro, criteria, items: [slugs]}`. Each item must have the matching theme.

## Areas
- **Boston:** back-bay, beacon-hill, north-end, west-end, downtown, chinatown, south-end, seaport,
  south-boston, fenway-kenmore, mission-hill, jamaica-plain, roxbury, dorchester, charlestown,
  east-boston, allston, brighton, roslindale, west-roxbury, hyde-park, mattapan.
- **Nearby:** cambridge (harvard/central/kendall/inman/porter squares), somerville (davis/union/assembly),
  brookline, newton, watertown, arlington, medford, quincy, milton, chelsea, revere.
- **Day trips:** salem, marblehead, rockport, gloucester, concord, lexington, lowell, plymouth, cape-cod,
  marthas-vineyard, nantucket, providence-ri, newport-ri, portsmouth-nh, berkshires.

## Workflow
1. **Discover:** run `stats.py` to find the emptiest category × area cells. Search tourism, government
   and editorial lists (meetboston.com, boston.gov, mass.gov, Boston Globe, Eater Boston, Atlas Obscura,
   Wikipedia lists). Append the names to `candidates.jsonl` after checking they aren't already in places or rejected.
2. **Research each candidate:**
   ```
   find the official site → if no proof it exists or is open: add to rejected.jsonl with a reason
   take address/hours/price from the official source; confirm with ≥1 independent source
   search "<name> permanently closed"; if sources conflict, lower confidence and add a note
   write the description and tips in your own words; assign taxonomy fields; validate
   ```
3. **Clean up every 25–50 records:** `validate.py` → `dedupe.py` → `geocode.py` → `stats.py`.
4. **Collections:** pick 15–50 of the best matching records per theme and write an original intro and criteria.
5. **Freshness:** recheck records where `last_verified` is more than 60 days old, restaurants first.
- **Parallel subagents:** split work by area. Each subagent only creates its own place files.
  Only the main agent edits taxonomy, collections, and the queue.

## Hard Rules
1. **Never invent facts.** Every fact must trace back to a URL in `sources`.
2. **No copied text.** Never paste reviews or editorial paragraphs. Write original descriptions.
3. Don't bulk-scrape Google Maps, Yelp, or TripAdvisor. Respect robots.txt and rate limits.
4. Only use images with a clear reuse license (e.g. Wikimedia Commons), with attribution. If unsure, use no image.
5. `validate.py` must pass before committing. Fix the record, never loosen the schema.
6. Use absolute dates (YYYY-MM-DD). Don't include personal info about private individuals.

## Writing Style
Write like a well-informed local friend: specific and practical. Give the best time to go, what to order,
and which T stop to use. Avoid "nestled", "hidden oasis", "must-visit", "vibrant", "something for everyone".

## Site Pages
`/` (search, theme cards, stats) · `/explore` (filters for area, category, price, theme, free; list/map toggle) ·
`/map` · `/place/[id]` (facts, mini-map, sources, nearby places) · `/collections/[id]` · `/areas/[area]` ·
`/about` (how the AI agent built and verified the guide). Mobile-first, fast, accessible.

## Commands (planned)
```bash
python scripts/validate.py   # also dedupe.py, geocode.py, stats.py, build_data.py
cd site && npm run dev       # npm run build → site/dist
```

## Milestones
1. Scaffold: schema, taxonomy, scripts, 20 hand-checked seed records
2. 200 records with the pipeline working
3. Site MVP + preview deploy
4. Scale to 1,000+ records
5. Collections + area pages
6. QA: random-sample accuracy check, performance, accessibility
7. Launch + report

## Current Status
- 2026-10-06: Plan written. No code or data yet. **Next:** Milestone 1.
