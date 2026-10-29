#!/usr/bin/env python3
"""Fill the app with made-up demo stores and today's deals so the map isn't empty.

  python3 seed_demo.py

Every store here is a demo listing (names end in "(demo)"): most are fictional, and the
two real ones (Farmer Horse Coffee, Stop & Shop Mission Hill) are marked as not having joined. Each gets an owner account
demo_<n> with DEMO_PASSWORD below (test-only). Running it again replaces today's demo
deals and leaves real stores, deals and accounts alone.
"""
import secrets
from datetime import date, datetime

import auth
import market

DEMO_PASSWORD = "demo-pass-2026"  # test accounts only, never a real password

# name, type, area, address, lat, lng, pickup window,
# deals: (item, details, qty, regular, deal price)
STORES = [
    ("Hanover Corner Bakery (demo)", "cafe-bakery", "North End", None, 42.3638, -71.0545, "18:30", "20:00", [
        ("Day-old cannoli box (4)", "Shells filled to order. Ricotta and chocolate chip.", 6, 14.00, 6.00),
        ("Surprise pastry bag", "Whatever didn't sell: sfogliatelle, lobster tails, biscotti.", 4, 18.00, 7.00),
        ("Pignoli cookies (half lb)", "Almond paste, pine nuts, no flour.", 5, 12.00, 5.00),
        ("Rum cake slices (2)", None, 3, 9.00, 4.00),
    ]),
    ("Back Bay Bread Co. (demo)", "cafe-bakery", "Back Bay", None, 42.3496, -71.0790, "19:00", "20:30", [
        ("Sourdough loaf", "Baked this morning. Toasts like a dream tomorrow.", 8, 9.00, 4.00),
        ("Croissant 3-pack", "Butter, almond or mixed, depending on what's left.", 5, 12.00, 5.00),
        ("Baguette pair", None, 6, 7.00, 3.00),
        ("Cinnamon bun 2-pack", "Reheat 5 min at 350°F and nobody will know.", 4, 10.00, 4.50),
    ]),
    ("Kendall Grind Cafe (demo)", "cafe-bakery", "Cambridge", None, 42.3628, -71.0868, "16:00", "18:00", [
        ("Sandwich of the day", "Usually turkey pesto or a veggie hummus wrap.", 5, 11.50, 5.00),
        ("Muffin + cold brew", "Muffin flavor is a coin flip. Cold brew is not.", 3, 8.50, 4.00),
        ("Grain bowl", "Farro, roasted veg, tahini. Contains sesame.", 4, 13.00, 6.00),
        ("Banana bread slice", None, 6, 4.50, 2.00),
    ]),
    ("Fenway Fresh Market (demo)", "grocery", "Fenway", None, 42.3440, -71.0972, "20:00", "22:00", [
        ("Produce rescue box", "About 5 lb of slightly bruised fruit and veg.", 10, 20.00, 8.00),
        ("Deli salad containers", "Pasta, potato or chickpea salad. Pint size.", 6, 9.00, 3.50),
        ("Rotisserie chicken", "Cooked this afternoon.", 4, 10.00, 5.00),
        ("Sushi tray (8 pc)", "Made today. Eat tonight.", 5, 12.00, 5.50),
        ("Flower bouquet", "A day or two from peak. Still pretty.", 3, 15.00, 6.00),
    ]),
    ("Southie Noodle House (demo)", "restaurant", "South Boston", None, 42.3352, -71.0475, "21:00", "22:30", [
        ("Dumpling tray (12)", "Pork and chive, pan-fried. Dipping sauce included.", 4, 16.00, 7.00),
        ("Fried rice family size", "Feeds 3. Ask for extra chili crisp.", 3, 22.00, 9.00),
        ("Dan dan noodles", "Spicy. Contains peanuts.", 5, 14.00, 6.00),
    ]),
    ("Davis Square Diner (demo)", "restaurant", "Somerville", None, 42.3967, -71.1223, "20:30", "21:30", [
        ("Mac and cheese bowl", "Three cheeses and a breadcrumb top.", 6, 13.00, 5.50),
        ("Slice of pie", "Apple or blueberry, whatever's in the case.", 5, 6.50, 2.50),
        ("Chicken soup quart", None, 4, 11.00, 4.50),
    ]),
    ("JP Corner Grocer (demo)", "grocery", "Jamaica Plain", None, 42.3097, -71.1151, "19:30", "21:00", []),
    ("Chinatown Bao Bakery (demo)", "cafe-bakery", "Chinatown", None, 42.3515, -71.0605, "18:00", "19:30", [
        ("Pork bun 4-pack", "Steamed this afternoon. Microwave 30 sec.", 6, 10.00, 4.00),
        ("Egg tart trio", None, 5, 7.50, 3.00),
        ("Taro roll", "Soft milk bread with taro filling.", 4, 4.00, 1.75),
    ]),
    ("Allston Taco Window (demo)", "restaurant", "Allston", None, 42.3530, -71.1320, "21:30", "23:00", [
        ("Taco trio", "Carnitas, chicken tinga or roasted squash.", 8, 12.00, 5.00),
        ("Burrito, as big as your head", "Rice, beans, choice of filling.", 4, 13.50, 6.00),
    ]),
    ("Seaport Salad Bar (demo)", "cafe-bakery", "Seaport", None, 42.3505, -71.0450, "15:00", "17:00", [
        ("Big green salad", "Kale, quinoa, apple, cheddar. Dressing on the side.", 7, 14.00, 6.00),
        ("Soup + bread", "Tomato or lentil.", 5, 9.50, 4.00),
        ("Yogurt parfait", "Granola kept separate so it stays crunchy.", 4, 6.50, 2.50),
    ]),
    # The two stores below are real places, listed here as demo entries only: they have not
    # joined the app. Addresses checked against each store's own listing (2026-10-29).
    ("Farmer Horse Coffee (demo)", "cafe-bakery", "Back Bay", "374 Massachusetts Ave, Boston, MA 02115",
     42.3436, -71.0851, "17:30", "19:30", [
        ("Walnut muffins (2)", "Baked this morning, still soft. Good with a cortado.", 6, 8.00, 3.50),
        ("Pastry case surprise bag", "Whatever's left from the case at closing.", 3, 12.00, 5.00),
    ]),
    ("Stop & Shop Mission Hill (demo)", "grocery", "Mission Hill", "1620 Tremont St, Boston, MA 02120",
     42.3334, -71.1048, "19:00", "21:00", [
        ("Bananas (bunch of 6)", "Spotty and sweet. Perfect for banana bread or smoothies.", 12, 2.50, 0.99),
        ("Bakery bread loaf", "Today's in-store bake.", 6, 4.50, 2.00),
        ("Salad kit", "Best-by tomorrow.", 8, 4.99, 2.00),
    ]),
]


# Placeholder illustrations (public/img/) for some demo items, so the list shows a mix of
# photos and emoji tiles. Real owners upload their own photos.
PLACEHOLDER_IMAGES = {
    "Walnut muffins (2)": "img/muffin.svg",
    "Bananas (bunch of 6)": "img/bananas.svg",
    "Croissant 3-pack": "img/croissant.svg",
    "Sourdough loaf": "img/bread.svg",
    "Bakery bread loaf": "img/bread.svg",
    "Big green salad": "img/salad.svg",
    "Grain bowl": "img/salad.svg",
    "Dumpling tray (12)": "img/dumplings.svg",
    "Produce rescue box": "img/produce-box.svg",
}


def main() -> None:
    users, stores, deals = auth.load_users(), market.load_stores(), market.load_deals()
    today = date.today().isoformat()
    for n, (name, kind, area, address, lat, lng, start, end, items) in enumerate(STORES, 1):
        username = f"demo_{n}"
        if not auth.find_user(users, username):
            auth.signup(users, username, DEMO_PASSWORD, "owner")
        store, errors = market.save_store(stores, username, {
            "name": name, "type": kind, "area": area, "address": address, "lat": lat, "lng": lng,
            "pickup_start": start, "pickup_end": end,
            "description": "Demo listing for testing. This store hasn't joined the app."
            if address else "Demo store for testing. Not a real business.",
        })
        if errors:
            raise SystemExit(f"{name}: {errors}")
        deals = [d for d in deals if not (d["store_id"] == store["id"] and d["pickup_date"] == today)]
        for item, details, qty, regular, price in items:
            deals.append({
                "id": secrets.token_hex(5), "store_id": store["id"], "name": item, "description": details or "",
                "quantity": qty, "original_price": regular, "price": price, "pickup_date": today,
                "pickup_start": start, "pickup_end": end, "image": PLACEHOLDER_IMAGES.get(item),
                "created": datetime.now().isoformat(timespec="seconds"),
            })
    auth.save_users(users)
    market.save_stores(stores)
    market.save_deals(deals)
    print(f"{len(STORES)} demo stores, {sum(len(s[-1]) for s in STORES)} deals for {today}. "
          f"Owner logins: demo_1 … demo_{len(STORES)} (password in seed_demo.py)")


if __name__ == "__main__":
    main()
