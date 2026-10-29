#!/usr/bin/env python3
"""Tiny web server for the Boston Guide. No installs needed (Python standard library only).

  python3 server.py        then open http://localhost:8000

  GET    /api/places          all places                       (anyone)
  POST   /api/places          add a place                      (logged in)
  POST   /api/signup          {username, password}             create account + log in
  POST   /api/login           {username, password}             log in
  POST   /api/logout                                           log out
  GET    /api/me              profile: username, saved, added  (logged in)
  POST   /api/me/saved        {id}                             save a place (logged in)
  DELETE /api/me/saved/<id>                                    unsave a place (logged in)

End-of-day deals (see market.py):
  GET    /api/market          stores + today's deals with items left          (anyone)
  POST   /api/store           create/update my store                          (owner)
  POST   /api/deals           {name, quantity, original_price, price, pickup_date, ...}  (owner)
  POST   /api/deals/<id>/end  stop selling a deal                             (owner of its store)
  POST   /api/orders          {deal_id, qty}  reserve for pickup              (customer)
  POST   /api/orders/<id>/cancel                                              (that customer or the store)
  POST   /api/orders/<id>/pickup  mark picked up                              (owner of its store)
"""
import json
import os
import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import auth
import market
from validate import check_place, load_places, save_places, slugify

PORT = int(os.environ.get("PORT", 8000))
PUBLIC_DIR = Path(__file__).parent / "public"
MAX_BODY = 3_000_000  # bytes; room for one deal photo
UPLOAD_RE = re.compile(r"^/uploads/([0-9a-f]{10}\.(jpg|png))$")  # only names market.py creates
data_lock = threading.Lock()  # one writer at a time for every file in data/


class Handler(SimpleHTTPRequestHandler):
    # ---------- helpers ----------
    def end_headers(self) -> None:
        # Make browsers re-check page files so edits show up without a hard refresh
        if getattr(self, "static_file", False):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def send_json(self, status: int, data, cookie: str | None = None) -> None:
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > MAX_BODY:
                return None
            data = json.loads(self.rfile.read(length) or b"{}")
            return data if isinstance(data, dict) else None
        except ValueError:
            return None

    def current_user(self, users: list) -> dict | None:
        username = auth.session_username(self.headers.get("Cookie"))
        return auth.find_user(users, username) if username else None

    def require_login(self, users: list, role: str | None = None) -> dict | None:
        user = self.current_user(users)
        if not user:
            self.send_json(401, {"errors": ["Please log in first"]})
        elif role and user.get("role", "customer") != role:
            self.send_json(403, {"errors": [f"Only {role} accounts can do that"]})
            return None
        return user

    def me(self, user: dict) -> dict:
        """Profile plus the deals side: an owner's store dashboard or a customer's reservations."""
        data = auth.profile(user, load_places())
        orders = market.load_orders()
        if data["role"] == "owner":
            store = market.store_of(market.load_stores(), user["username"])
            data.update(market.owner_view(store, market.load_deals(), orders))
        else:
            data["orders"] = market.customer_orders(orders, user["username"])
        return data

    # ---------- routes ----------
    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/places":
            self.send_json(200, load_places())
        elif path == "/api/market":
            with data_lock:
                self.send_json(200, market.public_market(market.load_stores(), market.load_deals()))
        elif path == "/api/me":
            with data_lock:
                users = auth.load_users()
                user = self.require_login(users)
                if user:
                    self.send_json(200, self.me(user))
        elif UPLOAD_RE.match(path):
            self.send_upload(UPLOAD_RE.match(path))
        else:
            self.static_file = True
            super().do_GET()

    def send_upload(self, match) -> None:
        file = market.UPLOADS_DIR / match.group(1)
        if not file.is_file():
            self.send_error(404)
            return
        body = file.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "image/png" if match.group(2) == "png" else "image/jpeg")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=86400")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        path = self.path.split("?")[0]
        if path == "/api/logout":
            auth.end_session(self.headers.get("Cookie"))
            self.send_json(200, {"ok": True}, cookie=auth.clear_cookie())
            return

        body = self.read_json()
        if body is None:
            self.send_json(400, {"errors": ["Body must be a JSON object"]})
            return

        with data_lock:
            users = auth.load_users()
            if path == "/api/signup":
                user, errors = auth.signup(users, body.get("username"), body.get("password"),
                                           body.get("role", "customer"))
                if errors:
                    self.send_json(400, {"errors": errors})
                    return
                auth.save_users(users)
                token = auth.start_session(user["username"])
                self.send_json(201, self.me(user), cookie=auth.session_cookie(token))

            elif path == "/api/login":
                user = auth.check_login(users, body.get("username"), body.get("password"))
                if not user:
                    self.send_json(401, {"errors": ["Wrong username or password"]})
                    return
                token = auth.start_session(user["username"])
                self.send_json(200, self.me(user), cookie=auth.session_cookie(token))

            elif path == "/api/me/saved":
                user = self.require_login(users)
                if not user:
                    return
                place_id = body.get("id")
                if not any(p["id"] == place_id for p in load_places()):
                    self.send_json(404, {"errors": ["No such place"]})
                    return
                if place_id not in user["saved"]:
                    user["saved"].append(place_id)
                    auth.save_users(users)
                self.send_json(200, auth.profile(user, load_places()))

            elif path == "/api/places":
                user = self.require_login(users)
                if user:
                    self.add_place(body, user)
            elif path.startswith(("/api/store", "/api/deals", "/api/orders")):
                self.market_post(path, body, users)
            else:
                self.send_json(404, {"errors": ["Not found"]})

    def do_DELETE(self):
        path = self.path.split("?")[0]
        prefix = "/api/me/saved/"
        if not path.startswith(prefix):
            self.send_json(404, {"errors": ["Not found"]})
            return
        place_id = path[len(prefix):]
        with data_lock:
            users = auth.load_users()
            user = self.require_login(users)
            if not user:
                return
            if place_id in user["saved"]:
                user["saved"].remove(place_id)
                auth.save_users(users)
            self.send_json(200, auth.profile(user, load_places()))

    def market_post(self, path: str, body: dict, users: list) -> None:
        """Deal routes. Called with data_lock held. Every check uses the server-side session user."""
        parts = path.strip("/").split("/")  # e.g. ["api", "orders", "<id>", "cancel"]
        stores, deals, orders = market.load_stores(), market.load_deals(), market.load_orders()

        if path == "/api/store":
            user = self.require_login(users, "owner")
            if not user:
                return
            store, errors = market.save_store(stores, user["username"], body)
            if errors:
                self.send_json(400, {"errors": errors})
                return
            market.save_stores(stores)
            self.send_json(200, self.me(user))

        elif path == "/api/deals":
            user = self.require_login(users, "owner")
            if not user:
                return
            store = market.store_of(stores, user["username"])
            if not store:
                self.send_json(400, {"errors": ["Set up your store first"]})
                return
            deal, errors = market.add_deal(deals, store, body)
            if errors:
                self.send_json(400, {"errors": errors})
                return
            market.save_deals(deals)
            self.send_json(201, self.me(user))

        elif len(parts) == 4 and parts[1] == "deals" and parts[3] == "end":
            user = self.require_login(users, "owner")
            if not user:
                return
            deal = market.find(deals, parts[2])
            store = market.store_of(stores, user["username"])
            if not deal or not store or deal["store_id"] != store["id"]:
                self.send_json(404, {"errors": ["No such deal in your store"]})
                return
            deal["quantity"] = 0  # existing reservations stay valid
            market.save_deals(deals)
            self.send_json(200, self.me(user))

        elif path == "/api/orders":
            user = self.require_login(users, "customer")
            if not user:
                return
            order, errors = market.reserve(deals, orders, user["username"], body)
            if errors:
                self.send_json(400, {"errors": errors})
                return
            market.save_deals(deals)
            market.save_orders(orders)
            self.send_json(201, {"order": order, "me": self.me(user)})

        elif len(parts) == 4 and parts[1] == "orders" and parts[3] in ("cancel", "pickup"):
            user = self.require_login(users)
            if not user:
                return
            order = market.find(orders, parts[2])
            store = market.store_of(stores, user["username"])
            is_store = bool(order and store and order["store_id"] == store["id"])
            is_customer = bool(order and order["customer"] == user["username"])
            if not order or not (is_store or (is_customer and parts[3] == "cancel")):
                self.send_json(404, {"errors": ["No such reservation"]})
                return
            if order["status"] != "reserved":
                self.send_json(400, {"errors": [f"This reservation is already {order['status'].replace('_', ' ')}"]})
                return
            if parts[3] == "cancel":
                market.cancel(deals, order)
                market.save_deals(deals)
            else:
                order["status"] = "picked_up"
            market.save_orders(orders)
            self.send_json(200, self.me(user))
        else:
            self.send_json(404, {"errors": ["Not found"]})

    def add_place(self, place: dict, user: dict) -> None:
        places = load_places()
        place["id"] = slugify(place.get("name", ""))
        place.setdefault("tags", [])
        place.setdefault("website", None)
        place["verified"] = False
        place["added_by"] = user["username"]
        try:
            place["lat"], place["lng"] = float(place["lat"]), float(place["lng"])
        except (KeyError, TypeError, ValueError):
            pass  # check_place reports it

        errors = check_place(place)
        if any(p["id"] == place["id"] for p in places):
            errors.append("A place with this name already exists")
        if errors:
            self.send_json(400, {"errors": errors})
            return
        places.append(place)
        save_places(places)
        self.send_json(201, place)


if __name__ == "__main__":
    handler = partial(Handler, directory=str(PUBLIC_DIR))
    print(f"Boston Last Call running at http://localhost:{PORT}  (Ctrl+C to stop)")
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), handler).serve_forever()
    except KeyboardInterrupt:
        pass
