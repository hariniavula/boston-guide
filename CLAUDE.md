# CLAUDE.md — The Ultimate Boston Guide

Read fully before acting. Update **Current Status** at the end of every session.

## Overview
A large, interactive guide to Boston and nearby areas (Harini Avula, Northeastern final project). It covers
restaurants, cafes, museums, attractions, parks, photo spots, shopping, entertainment, historic sites,
activities, hidden gems, and day trips. The AI agent (you) finds places, researches them, and adds them to
the data. **Scale and accuracy together are the point:** aim for hundreds, then thousands, of accurate places all throughout Boston and surrounding areas.

## Boston Last Call (end-of-day deals) — the main app at `/`
Restaurants, grocery stores, cafes and bakeries post leftover food near closing time at a discount;
customers reserve it and pick it up in the store's pickup window, paying at the counter (no online payment).
- **Store types:** grocery, cafe-bakery ("Cafe & bakery"), restaurant. Old "cafe"/"bakery" stores are
  converted when stores.json is loaded.
- **Two account roles** (`"role"` in users.json): `customer` reserves deals; `owner` runs one store.
  Older accounts without a role are customers.
- **Owner flow:** sign up as owner → set up store (name, type, area, address, location picked on the map,
  usual pickup window) → post items with quantity, regular price, deal price, pickup day (today up to 6 days ahead) and window
  → see reservations with pickup codes → mark "Picked up" or "No-show" (puts items back on sale).
- **Customer flow:** browse list + map (coloured dot = deals listed, grey = nothing listed) → Reserve 1–5
  → get a 5-letter pickup code under "My pickups" → can cancel (items go back on sale).
- Code: `market.py` (stores/deals/orders, all checks), routes in server.py, `public/index.html` + `app.js`.
- Data (gitignored, created on first use): `data/stores.json`, `data/deals.json`, `data/orders.json`.
- `python3 seed_demo.py` adds 16 real stores as demo listings, chosen by the user, across Mission Hill,
  Back Bay, Seaport, North End, Chinatown, East Boston and Cambridge, with today's deals, item photos in public/img/ (items without
  a photo show an emoji tile), and owner logins `demo_1`…`demo_16` (test password in that file). Each
  store's description says it hasn't joined the app. Don't present real businesses as having joined.
- The original city guide still works at `/guide.html` (`public/guide.js`), using places.json.

## Keep It Simple
Plain **JavaScript + Python + JSON**. No frameworks, no build step, no npm, no pip installs.
Python uses the standard library only. Leaflet is the only front-end library and loads from a CDN.
Don't add tools or dependencies without asking the user.

## Files
```
data/places.json      ← ALL places, one JSON array (the database)
validate.py           ← CATEGORIES/PRICES lists, check_place(), load/save; `python3 validate.py` checks the file
data/users.json       ← accounts (created on first sign-up; gitignored, never commit)
server.py             ← stdlib web server: serves public/, places, account and deals API (port 8000)
auth.py               ← password hashing, signup/login checks (with role), in-memory sessions, profile()
market.py             ← stores, deals, reservations: load/save + validation (end-of-day deals)
seed_demo.py          ← fictional demo stores + today's deals for testing
data/stores.json, deals.json, orders.json  ← deals data (gitignored)
data/uploads/         ← optional deal photos, <deal id>.jpg/png, served at /uploads/ (gitignored)
public/index.html     ← Last Call: deals list, map, sign up (customer/owner), reserve, my pickups, my store
public/app.js         ← deals front end
public/guide.html     ← original city guide (filters, list, map, saved places, add a place)
public/guide.js       ← city guide front end
public/style.css      ← shared theme: brick red (actions), green (grocery accents), sage, parchment; serif headings
public/logo.svg       ← app logo (bag + clock + leaf), also the favicon
public/img/*.svg      ← placeholder food illustrations used by some demo deals
.vscode/launch.json   ← "Run Boston Guide" (F5 in VS Code)
docs/demo-video/      ← demo video (MP4) + record_demo.py (headless Chrome over a pipe, stdlib), encode.swift
                        (AVFoundation MP4), prep_recording.py (backup/reseed/--restore), DEMO_SCRIPT.md
```
Run: `python3 server.py` → http://localhost:8000

## Place Format
```json
{
  "id": "mikes-pastry",            // slug of name, unique (server makes it from name)
  "name": "Mike's Pastry",
  "category": "dessert",           // one of CATEGORIES in validate.py
  "area": "North End",             // neighborhood or town, Title Case
  "address": "300 Hanover St, Boston, MA 02113",   // or null
  "lat": 42.3643, "lng": -71.0543, // required; must be within the Boston/day-trip box
  "price": "$",                    // "free" | "$" (<$15) | "$$" ($15–40) | "$$$" ($40+), per person
  "description": "1–3 original sentences.", //not required
  "tags": ["cannoli", "budget"],   // lowercase-hyphen words
  "website": "https://...",        // or null
  "verified": false,               // true only after checking official site + 1 other source
  "sources": ["https://..."],      // optional: URLs used to verify (official first)
  "notes": "..."                   // optional, internal: e.g. "coordinates geocoded from address via OpenStreetMap"
}
```
- **Categories:** restaurant, cafe, dessert, bar, museum, attraction, park, photo-spot, historic-site,
  shopping, entertainment, activity. To add one, edit `CATEGORIES` in **both** validate.py and public/app.js.
- **Useful tags** for themed browsing: budget, photo-spot, hidden-gem, date-idea, rainy-day, family,
  day-trip, waterfront, late-night, student-favorite, freedom-trail.
- **Areas:** Boston neighborhoods (Back Bay, Beacon Hill, North End, Downtown, Chinatown, South End, Seaport,
  South Boston, Fenway, Jamaica Plain, Charlestown, East Boston, Allston, Brighton, Roxbury, Dorchester...),
  nearby cities (Cambridge, Somerville, Brookline, Newton, Quincy...), and day trips (Salem, Concord,
  Lexington, Plymouth, Rockport, Cape Cod, Providence, Newport...). Use the same spelling every time;
  the area dropdown is built from these values.

## Adding Places (the agent's job)
1. Pick a gap (category × area with few places). Search tourism, city and editorial lists for candidates.
2. Check that it isn't already in places.json (search by name).
3. Verify it exists and is open using the official site + 1 independent source. Get the address and coordinates.
4. Write the description in your own words. Set `verified: true` only if step 3 succeeded.
5. Add to `data/places.json` (keep it a valid JSON array), then run `python3 validate.py`. It must show 0 problems.
- Add places in batches of 10–25 and validate after each batch.
- Subagents: give each one a different area. Have them **return** JSON objects instead of editing
  places.json, then merge the results yourself (prevents write conflicts).

## Hard Rules
1. **Never invent facts.** If unsure, leave it null, or don't add the place.
2. **No copied text.** Never paste reviews or editorial paragraphs.
4. Always escape user text in the front end (use `esc()` in app.js). Never insert raw strings into innerHTML.
5. Keep places.json pretty-printed (2-space indent) so git diffs stay readable.

## Writing Style
Write like a local friend: specific and practical. Say what to order, when to go, and what's nearby.
Avoid "nestled", "hidden oasis", "must-visit", "vibrant", "something for everyone".

## User Accounts (sign up, log in, profile, saved places)
Anyone can browse without an account. An account lets a user **save places** and **add new places**.
Build it with the Python standard library only (`hashlib`, `secrets`, `hmac`, `http.cookies`). No auth libraries.

**Data:** `data/users.json`, a JSON array. It is **gitignored** and must never be committed.
```json
{
  "username": "harini",              // 3–20 chars, lowercase letters/numbers/_ only, unique
  "password_hash": "<hex>",          // hashlib.pbkdf2_hmac("sha256", pw, salt, 200_000)
  "salt": "<hex>",                   // secrets.token_bytes(16), one per user
  "created": "2026-10-06",
  "saved": ["mikes-pastry"]          // place ids
}
```
Places added by a user get `"added_by": "<username>"` and `"verified": false`.

**Sessions:** on login, create `secrets.token_urlsafe(32)` and keep it in a `sessions` dict in server.py
(token → username; it's fine that restarting the server logs everyone out). Send it as a cookie:
`session=<token>; HttpOnly; SameSite=Lax; Path=/`. Logout deletes the token.

**API (add to server.py):**
| Method | Path | Login? | Does |
|---|---|---|---|
| POST | `/api/signup` | no | `{username, password}` → create user, log them in |
| POST | `/api/login` | no | `{username, password}` → set the session cookie |
| POST | `/api/logout` | yes | clear the session |
| GET | `/api/me` | yes | `{username, created, saved, added}` (401 if logged out) |
| POST | `/api/me/saved` | yes | `{id}` → save a place |
| DELETE | `/api/me/saved/<id>` | yes | unsave a place |
| POST | `/api/places` | **yes** | add a place (now requires login; sets `added_by`) |

**Front end:**
- Header shows "Log in / Sign up" when logged out, or "@username" (opens the profile) plus "Log out" when logged in.
- One dialog with Log in / Sign up tabs. Show the server's error messages.
- A ♥ save button on each card and popup. If logged out, clicking it opens the login dialog.
- Profile view: username, member since, **Saved places** list, **Places I added** list. Clicking one zooms the map.
- The "+ Add a place" button opens the login dialog if the user is logged out.
- On page load, call `/api/me` to find out who's logged in.

**Security rules:**
1. Never store or log plain-text passwords. Compare hashes with `hmac.compare_digest`.
2. Password must be at least 8 characters. Use the same error ("Wrong username or password") for an
   unknown user and a wrong password.
3. Check the session on the **server** for every protected route. Never trust a username sent by the browser.
4. Users can only change their own saved list. They can't edit or delete other users' places.
5. Use made-up test accounts during development (e.g. `testuser` / a generated password). Never use real passwords.
6. This is a class project, so it runs on localhost over HTTP. Before any public launch, it needs HTTPS and
   the `Secure` cookie flag.

**Files this adds:** `data/users.json` (gitignored), with auth code in server.py (or a new `auth.py` if
server.py gets long), plus the dialog and profile markup in index.html and the logic in app.js.

## Current Status (2026-11-20)
- Demo video made (docs/demo-video/boston-last-call-demo.mp4, ~4 min): owner signs up as Farmer Horse Coffee
  (user chose the real name; on-screen disclaimer), lists 2 muffins; customer reserves both, cancels one, other is
  picked up. A 1:45 cut (boston-last-call-demo-short.mp4: store first, no filters or title slides, longer cancel scene) comes from `record_demo.py --short`; `--no-captions` makes the caption-free copy (…-short-nocaptions.mp4). Re-record: see DEMO_SCRIPT.md. Note: a customer's My pickups only shows
  "Picked up" after a page reload (no polling for customers).
- Boston Last Call: cafe and bakery merged into one type; green grocery-style list (category chips, hero
  banner, rounded product cards with discount pills) with maroon kept for buttons; logo in the header and
  the sign-in dialog; role cards with icons on sign-up; header "City guide" link removed (page still works).
- Optional deal photos (resized in the browser, saved to data/uploads/), emoji tiles or placeholder
  illustrations when there's no photo, pickup countdowns.
- My store is a full-page dashboard now (not a popup): it hides the filters, list and map while open; "← Back to
  deals" or the My store button closes it. Stat cards, reservations + listings on the left, "List an item" form on the right.
- Owners get live updates: every 15 s the page checks /api/me; new reservations show a "New" tag in
  My store and a green alert (a popover). Header count updates too.
- Demo seed: 16 real stores, 39 deals (fictional stores removed 2026-10-29). Only 4 stores have photos so
  far; the user is finding photos for the rest. Deals can be listed for today or up to 6 days ahead;
  the seed lists every demo deal for today; a store whose window has passed gets a 90-min window from the next half hour (tomorrow only after 22:30).
  The user may send more stores to add. server.py reads PORT from the environment (default 8000).
- The city guide (99 places) is at /guide.html (no header link now). Ideas next: favourite stores, pickup reminders, a weekly
  history for owners, letting the guide's food places invite owners to join.
