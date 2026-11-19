#!/usr/bin/env python3
"""Fill the app with demo stores and today's deals so the map isn't empty.

  python3 seed_demo.py

Every store here is a real business added as a demo listing (owner logins demo_1, demo_2, ...).
None of them has joined the app, and each store's description says so. Each gets an owner account
demo_<n> with DEMO_PASSWORD below (test-only). Running it again rebuilds the demo
stores and today's deals, and leaves stores, deals and accounts made in the app alone.
"""
import secrets
from datetime import date, datetime, timedelta

import auth
import market

DEMO_PASSWORD = "demo-pass-2026"  # test accounts only, never a real password

# name, type, area, address, lat, lng, pickup window,
# deals: (item, details, qty, regular, deal price, image or None)
# These are real stores listed as demo data at the user's request. None of them has joined the
# app; each store's description says so. Addresses checked 2026-10-29. Item photos from the user.
STORES = [
    ("Farmer Horse Coffee", "cafe-bakery", "Back Bay", "374 Massachusetts Ave, Boston, MA 02115",
     42.3436, -71.0851, "17:30", "19:30", [
        ("Walnut muffin", "Baked this morning, still soft. Good with a cortado.", 6, 4.50, 2.00,
         "img/walnut-muffin.jpg"),
        ("Blueberry muffin", "Sugar-topped and packed with blueberries.", 5, 4.50, 2.00,
         "img/blueberry-muffin.jpg"),
        ("Lemon poppyseed scone", "Lemon glaze on top. Warm it for a minute.", 4, 4.75, 2.00,
         "img/lemon-poppyseed.jpg"),
    ]),
    ("Stop & Shop Mission Hill", "grocery", "Mission Hill", "1620 Tremont St, Boston, MA 02120",
     42.3334, -71.1048, "19:00", "21:00", [
        ("Apples, pack of 4", "Crisp and fine for snacking or baking. A few small bruises.", 3, 5.99, 2.50, None),
        ("Ripe bananas", "Spotty and sweet. Perfect for banana bread or smoothies.", 2, 2.50, 0.99,
         "img/bananas.svg"),
    ]),
    ("Vester", "cafe-bakery", "Cambridge", "73 Ames St, Cambridge, MA 02142",
     42.3636, -71.0886, "16:30", "18:00", [  # closes 6 PM weekdays (spinach.guide)
        ("Apple cider donuts, pack of 2", "Cake donuts rolled in cinnamon sugar. Made this morning.", 4, 7.00, 3.00,
         "img/apple-cider-donuts.webp"),
        ("Smoked salmon croissant", "Buttery croissant with smoked salmon and cream cheese.", 3, 14.00, 6.00,
         "img/smoked-salmon-croissant.jpg"),
        ("Blueberry muffins, pack of 2", "Crumb-topped, studded with blueberries.", 5, 9.00, 4.00,
         "img/blueberry-muffins.jpg"),
    ]),
    ("Crispy Dough Pizzeria", "restaurant", "Mission Hill", "1514 Tremont St, Boston, MA 02120",
     42.3322, -71.0996, "21:30", "23:00", [  # open until 11 PM (zabihah.com)
        ("Buffalo chicken slice", "Breaded chicken, buffalo sauce, mozzarella and parsley. Big NY-style slice.",
         6, 5.50, 2.50, "img/buffalo-chicken-slice.webp"),
    ]),
    # Added 2026-10-29. Pickup windows end at or before each store's listed closing time;
    # where sources disagreed or didn't list hours it says "est.". Prices are estimates unless noted.
    ("Green Haus Cafe", "cafe-bakery", "Mission Hill", "1520 Tremont St, Boston, MA 02120",
     42.3322, -71.0998, "15:00", "16:30", [  # closes 4:30 PM weekdays (Uber Eats)
        ("Breakfast sandwich on a bagel", "Egg and cheese on a bagel, made this morning.", 3, 8.50, 3.75, None),
        ("Baguette sandwich", "On the house baguette. Ask which ones are left.", 4, 11.99, 5.00, None),  # $10.99–13.99 (ezCater)
    ]),
    ("Elephantine Bakery", "cafe-bakery", "Seaport", "332 Congress St, Boston, MA 02210",
     42.3511, -71.0491, "13:00", "14:00", [  # 8 AM–2 PM, closed Tuesdays (Harvard Crimson)
        ("Pistachio twice-baked croissant", "Pistachio frangipane inside and on top, dusted with rose sugar.",
         3, 8.50, 4.00, None),  # $8.50 (online ordering listing)
        ("Almond croissant", "Flaky, filled with almond cream.", 4, 6.00, 2.75, None),
        ("Sourdough loaf", "Baked this morning.", 2, 10.00, 4.50, None),
    ]),
    ("Regina Pizzeria", "restaurant", "North End", "11 1/2 Thacher St, Boston, MA 02113",
     42.3653, -71.0576, "20:30", "22:00", [  # closes 9–10 PM depending on the day (sources differ)
        ("Margherita pizza, small", "Brick-oven pie from the last bake of the night.", 3, 16.00, 7.00, None),
        ("Giambotta pizza, small", "Regina's loaded pie: sausage, pepperoni, salami, mushrooms, peppers, onions.",
         2, 22.00, 9.50, None),
    ]),
    ("Bova's Bakery", "cafe-bakery", "North End", "134 Salem St, Boston, MA 02113",
     42.3652, -71.0556, "21:00", "23:30", [  # open 24 hours
        ("Cannoli, pack of 3", "Ricotta filling with chocolate chips.", 5, 12.00, 5.00, None),
        ("Lobster tails, pack of 2", "Flaky shells with cream filling.", 3, 10.00, 4.50, None),
        ("Arancini, pack of 2", "Fried rice balls with meat sauce and cheese.", 4, 9.00, 4.00, None),
    ]),
    ("Flour Bakery + Cafe", "cafe-bakery", "Seaport", "12 Farnsworth St, Boston, MA 02210",
     42.3514, -71.0488, "18:00", "19:00", [  # closes 7–8 PM weekdays (sources differ)
        ("Sticky bun", "Flour's famous pecan sticky bun.", 4, 5.50, 2.50, None),
        ("Banana bread slice", "Thick slice, moist and not too sweet.", 5, 4.50, 2.00, None),
        ("Chocolate chip cookies, pack of 2", "Big and chewy.", 6, 6.00, 2.50, None),
    ]),
    ("H Mart Cambridge", "grocery", "Cambridge", "581 Massachusetts Ave, Cambridge, MA 02139",
     42.3652, -71.1024, "19:30", "21:00", [  # 9 AM–9 PM
        ("Kimbap roll", "Seaweed rice roll with vegetables and egg. Made today.", 6, 7.99, 3.50, None),
        ("Sushi combo tray", "Assorted rolls from the prepared foods case.", 5, 10.99, 5.00, None),
        ("Japchae container", "Sweet potato glass noodles with vegetables.", 4, 8.99, 4.00, None),
    ]),
    ("Pinocchio's Pizza & Subs", "restaurant", "Cambridge", "74 Winthrop St, Cambridge, MA 02138",
     42.3720, -71.1203, "22:00", "23:59", [  # open until 1 AM or later
        ("Sicilian slice, tomato basil", "Thick square slice, their classic.", 8, 4.50, 2.00, None),
        ("Sicilian slice, pepperoni", "Thick square slice with crispy pepperoni.", 6, 4.75, 2.00, None),
    ]),
    ("Trader Joe's Back Bay", "grocery", "Back Bay", "500 Boylston St, Boston, MA 02116",
     42.3504, -71.0740, "19:30", "21:00", [  # 9 AM–9 PM (Boston.com, 2024)
        ("Avocado ranch salad kit", "Best-by tomorrow.", 6, 4.49, 1.75, "img/tj-avocado-ranch-salad.jpg"),
        ("Flower bouquet", "A day or two from peak. Still pretty.", 4, 6.99, 3.00, "img/tj-flowers.webp"),
        ("Gluten-free baguette", "Last day on the shelf. Great toasted.", 4, 4.99, 2.00, "img/tj-gf-baguette.webp"),
        ("Greek nonfat yogurt (plain)", "5.3 oz cups, close to date.", 8, 1.29, 0.50, "img/tj-greek-yogurt.jpg"),
    ]),
    ("Love Art Sushi", "restaurant", "Seaport", "53 Northern Ave, Boston, MA 02210",
     42.3498, -71.0414, "20:30", "22:00", [  # hours est.
        ("California roll", "Crab, avocado and cucumber. 8 pieces.", 5, 9.00, 4.00, None),
        ("Salmon avocado roll", "8 pieces, made tonight.", 4, 10.00, 4.50, None),
        ("Spicy tuna roll", "8 pieces with spicy mayo.", 4, 10.00, 4.50, None),
    ]),
    ("Gene's Chinese Flatbread Cafe", "restaurant", "Chinatown", "86 Bedford St, Boston, MA 02111",
     42.3534, -71.0596, "17:00", "18:30", [  # closes 6:30 PM, cash only (Time Out)
        ("Lamb flatbread sandwich", "Chopped lamb and onions in a griddled flatbread.", 5, 7.00, 3.00,
         "img/genes-lamb-flatbread.webp"),
        ("Hand-pulled noodles, to go", "Wide hand-pulled noodles. Reheat in a pan with a splash of water.",
         4, 11.00, 5.00, "img/genes-hand-pulled-noodles.webp"),
    ]),
    ("Dumpling Cafe", "restaurant", "Chinatown", "695 Washington St, Boston, MA 02111",
     42.3512, -71.0631, "22:30", "23:59", [  # open late, until about 2 AM (sources differ)
        ("Soup dumplings, pack of 8", "Taiwanese-style pork soup dumplings. Steam to reheat.", 5, 10.00, 4.50, None),
        ("Pan-fried pork buns, pack of 4", "Crispy bottoms, juicy filling.", 4, 9.00, 4.00, None),
    ]),
    ("Santarpio's Pizza", "restaurant", "East Boston", "111 Chelsea St, Boston, MA 02128",
     42.3727, -71.0353, "20:30", "22:00", [  # 11:30 AM–10 PM daily, cash only
        ("Cheese pizza, small", "Thin crust, the East Boston classic.", 3, 14.00, 6.00, None),
        ("Lamb skewers, pack of 2", "Charcoal-grilled, with bread and hot peppers.", 4, 12.00, 5.50, None),
    ]),
]


def main() -> None:
    users, stores, deals = auth.load_users(), market.load_stores(), market.load_deals()
    today = date.today().isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    now = datetime.now().strftime("%H:%M")
    # Start the demo stores fresh each run (ids come from names, so renamed stores get clean ids).
    # Real stores and their deals are left alone; old reservations keep working without a store.
    old_ids = {s["id"] for s in stores if s["owner"].startswith("demo_")}
    stores = [s for s in stores if s["id"] not in old_ids]
    deals = [d for d in deals if d["store_id"] not in old_ids]
    for n, (name, kind, area, address, lat, lng, start, end, items) in enumerate(STORES, 1):
        username = f"demo_{n}"
        if not auth.find_user(users, username):
            auth.signup(users, username, DEMO_PASSWORD, "owner")
        store, errors = market.save_store(stores, username, {
            "name": name, "type": kind, "area": area, "address": address, "lat": lat, "lng": lng,
            "pickup_start": start, "pickup_end": end,
            "description": "Demo listing for testing. This store hasn't joined the app.",
        })
        if errors:
            raise SystemExit(f"{name}: {errors}")
        # Every demo deal is listed for today. If a store's usual window has already ended,
        # today's deals get a 90-minute window starting at the next half hour (demo only;
        # the store's usual window stays as it is). Only after 22:30 do they move to tomorrow.
        day, d_start, d_end = today, start, end
        if now >= end:
            t = datetime.now()
            mins = t.hour * 60 + t.minute
            begin = (mins // 30 + 1) * 30
            if begin + 60 <= 24 * 60 - 1:
                finish = min(begin + 90, 24 * 60 - 1)
                d_start, d_end = f"{begin // 60:02d}:{begin % 60:02d}", f"{finish // 60:02d}:{finish % 60:02d}"
            else:
                day = tomorrow
        for item, details, qty, regular, price, image in items:
            deals.append({
                "id": secrets.token_hex(5), "store_id": store["id"], "name": item, "description": details or "",
                "quantity": qty, "original_price": regular, "price": price, "pickup_date": day,
                "pickup_start": d_start, "pickup_end": d_end, "image": image,
                "created": datetime.now().isoformat(timespec="seconds"),
            })
    # Drop owner accounts left over from older, longer demo lists
    users = [u for u in users if not (u["username"].startswith("demo_")
             and u["username"][5:].isdigit() and int(u["username"][5:]) > len(STORES))]
    auth.save_users(users)
    market.save_stores(stores)
    market.save_deals(deals)
    print(f"{len(STORES)} demo stores, {sum(len(s[-1]) for s in STORES)} deals, all for today. "
          f"Owner logins: demo_1 … demo_{len(STORES)} (password in seed_demo.py)")


if __name__ == "__main__":
    main()
