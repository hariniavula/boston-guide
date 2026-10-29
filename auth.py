"""User accounts and login sessions (Python standard library only).

Users live in data/users.json (gitignored). Passwords are stored only as salted
PBKDF2 hashes. Sessions are kept in memory, so restarting the server logs everyone out.
"""
import hashlib
import hmac
import json
import re
import secrets
from datetime import date
from http.cookies import SimpleCookie
from pathlib import Path

USERS_FILE = Path(__file__).parent / "data" / "users.json"
USERNAME_RE = re.compile(r"^[a-z0-9_]{3,20}$")
MIN_PASSWORD = 8
ITERATIONS = 200_000
COOKIE_NAME = "session"
ROLES = ["customer", "owner"]  # owners run a store and list deals; customers reserve them

sessions: dict[str, str] = {}  # token -> username


def load_users() -> list:
    if not USERS_FILE.exists():
        return []
    with open(USERS_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_users(users: list) -> None:
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)
        f.write("\n")


def find_user(users: list, username: str) -> dict | None:
    return next((u for u in users if u["username"] == username), None)


def hash_password(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS).hex()


def signup(users: list, username: str, password: str, role: str = "customer") -> tuple[dict | None, list]:
    """Create a user (appends to users; caller saves). Returns (user, errors)."""
    username = (username or "").strip().lower()
    password = password or ""
    errors = []
    if not USERNAME_RE.match(username):
        errors.append("Username must be 3–20 characters: lowercase letters, numbers or _")
    if len(password) < MIN_PASSWORD:
        errors.append(f"Password must be at least {MIN_PASSWORD} characters")
    if role not in ROLES:
        errors.append("Choose customer or store owner")
    if not errors and find_user(users, username):
        errors.append("That username is taken")
    if errors:
        return None, errors
    salt = secrets.token_bytes(16)
    user = {"username": username, "password_hash": hash_password(password, salt),
            "salt": salt.hex(), "created": date.today().isoformat(), "role": role, "saved": []}
    users.append(user)
    return user, []


def check_login(users: list, username: str, password: str) -> dict | None:
    """Return the user if the password is right, else None (same result for unknown users)."""
    user = find_user(users, (username or "").strip().lower())
    salt = bytes.fromhex(user["salt"]) if user else b"\0" * 16
    attempt = hash_password(password or "", salt)  # always hash, so timing doesn't reveal usernames
    if user and hmac.compare_digest(attempt, user["password_hash"]):
        return user
    return None


def start_session(username: str) -> str:
    token = secrets.token_urlsafe(32)
    sessions[token] = username
    return token


def _token(cookie_header: str | None) -> str | None:
    if not cookie_header:
        return None
    cookie = SimpleCookie()
    try:
        cookie.load(cookie_header)
    except Exception:
        return None
    morsel = cookie.get(COOKIE_NAME)
    return morsel.value if morsel else None


def session_username(cookie_header: str | None) -> str | None:
    return sessions.get(_token(cookie_header) or "")


def end_session(cookie_header: str | None) -> None:
    sessions.pop(_token(cookie_header) or "", None)


def session_cookie(token: str) -> str:
    return f"{COOKIE_NAME}={token}; HttpOnly; SameSite=Lax; Path=/"


def clear_cookie() -> str:
    return f"{COOKIE_NAME}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"


def profile(user: dict, places: list) -> dict:
    """What the browser is allowed to see about the logged-in user (no password data)."""
    return {
        "username": user["username"],
        "created": user["created"],
        "role": user.get("role", "customer"),  # accounts made before roles existed are customers
        "saved": user["saved"],
        "added": [p["id"] for p in places if p.get("added_by") == user["username"]],
    }
