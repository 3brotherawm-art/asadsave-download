"""AsadSave User ID + plan check — LOCAL prototype module.

Koi database, koi network nahi. Sirf ID banana/check karna aur
plan (Free/Paid) ka faisla expiry se.
Paid prices FINAL (20 Dec 2026): 4K Plan Rs299/month, 8K Plan Rs499/month.
"""
import re
import secrets
from datetime import date, timedelta

# Confusing characters (0/O, 1/I/L) nahi rakhe taake WhatsApp par ID
# parhne/likhne mein ghalti na ho.
CHARSET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
ID_RE = re.compile(r"^AS-[A-HJ-KM-NP-Z2-9]{4}-[A-HJ-KM-NP-Z2-9]{4}$")

# TAJWEEZ (approval baaki): expiry ke baad itne din Paid chalta rahe.
GRACE_DAYS_PROPOSAL = 3

FREE_FEATURES = {"max_quality": "1080p", "mp3": True, "playlist": False}
PAID_PLANS = {
    "4K": {"price_rs_month": 299, "max_quality": "4K", "mp3": True, "playlist": False},
    "8K": {"price_rs_month": 499, "max_quality": "8K", "mp3": True, "playlist": True},
}
PAID_FEATURES = {"max_quality": "8K", "mp3": True, "playlist": True}


def generate_user_id() -> str:
    """Nayi User ID, masalan AS-7K2P-9QX4 (format example)."""
    part = lambda: "".join(secrets.choice(CHARSET) for _ in range(4))
    return f"AS-{part()}-{part()}"


def is_valid_user_id(user_id: str) -> bool:
    return bool(ID_RE.match((user_id or "").strip().upper()))


def plan_status(expiry: date | None, today: date | None = None,
                grace_days: int = GRACE_DAYS_PROPOSAL) -> dict:
    """Expiry se plan ka faisla.

    expiry None = kabhi Paid nahi liya -> Free.
    expiry >= today -> Paid active.
    expiry < today <= expiry+grace -> Paid (grace period, tajweez).
    us ke baad -> Free (files/history delete nahi hoti, sirf unlock band).
    """
    today = today or date.today()
    if expiry is None:
        return {"plan": "Free", "reason": "never_paid", **FREE_FEATURES}
    if today <= expiry:
        return {"plan": "Paid", "reason": "active",
                "days_left": (expiry - today).days, **PAID_FEATURES}
    if today <= expiry + timedelta(days=grace_days):
        return {"plan": "Paid", "reason": "grace_period_proposal",
                "grace_days_left": (expiry + timedelta(days=grace_days) - today).days,
                **PAID_FEATURES}
    return {"plan": "Free", "reason": "expired", **FREE_FEATURES}


# ---------------------------------------------------------------------------
# Cloudflare backend wiring (20 Dec 2026 live hua)
# Backend: Worker asadsave-backend + D1. Owner Panel wahi hai jahan Gon
# Activate Paid mein 4K/8K select karke plan active karta hai.
# Software sirf do public kaam karta hai: apni User ID register karna
# (taake Owner Panel Users mein nazar aye) aur apna plan check karna.
# Owner token software mein kabhi nahi hota.
# ---------------------------------------------------------------------------
import json as _json
from datetime import datetime, timezone

BACKEND_URL = "https://asadsave-backend.3brotherawm.workers.dev"

FREE_STATE = {"plan": "FREE", "effective_plan": "FREE", "status": "free",
              "unlock_4k": False, "unlock_8k": False, "expires_at": None,
              "price_pkr": 0}


class PlanCheckError(Exception):
    """Backend se plan nahi mila (internet/server). Caller cached plan use kare."""


def _parse_iso(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def normalize_plan_response(data, now=None):
    """Backend jawab -> mehfooz plan state.

    Server pehle hi expiry par effective Free bhejta hai, lekin software
    khud bhi expiry check karta hai: expiry guzar chuki ho to unlock
    flags jo bhi hon, plan Free hi rahega. 4K plan sirf 4K kholta hai,
    8K plan 4K + 8K dono.
    """
    now = now or datetime.now(timezone.utc)
    if not isinstance(data, dict) or not data.get("ok"):
        raise PlanCheckError((data or {}).get("error") or "Plan check nahi hua")
    effective = str(data.get("effective_plan") or "FREE").upper()
    if effective not in ("FREE", "4K", "8K"):
        effective = "FREE"
    expires_at = data.get("expires_at")
    expiry_dt = _parse_iso(expires_at)
    if effective != "FREE" and (expiry_dt is None or expiry_dt <= now):
        # Expiry khatam (ya expiry hai hi nahi) -> auto Free.
        return {**FREE_STATE, "status": "expired", "expires_at": expires_at,
                "checked_at": now.isoformat()}
    return {
        "plan": str(data.get("plan") or effective).upper(),
        "effective_plan": effective,
        "status": data.get("status") or ("free" if effective == "FREE" else "active"),
        "unlock_4k": effective in ("4K", "8K") and bool(data.get("unlock_4k", True)),
        "unlock_8k": effective == "8K" and bool(data.get("unlock_8k", True)),
        "expires_at": expires_at,
        "price_pkr": data.get("price_pkr") or 0,
        "checked_at": now.isoformat(),
    }


def cached_plan_state(cache, now=None):
    """Offline ke liye: aakhri successful check ka cache.

    Cached Paid sirf apni expiry tak chalta hai; expiry guzar jaye to
    internet ho ya na ho, plan Free ho jata hai. Cache na ho to Free.
    """
    now = now or datetime.now(timezone.utc)
    if not isinstance(cache, dict):
        return dict(FREE_STATE)
    try:
        return normalize_plan_response({"ok": True, **cache}, now=now)
    except PlanCheckError:
        return dict(FREE_STATE)


def is_quality_unlocked(quality, state):
    """'4K Ultra HD' / '8K' is plan state mein khuli hai ya nahi."""
    if not state:
        return False
    if quality == "4K Ultra HD":
        return bool(state.get("unlock_4k"))
    if quality == "8K":
        return bool(state.get("unlock_8k"))
    return True


def _default_opener(url, payload, timeout):
    from urllib.request import Request, urlopen
    req = Request(url, data=_json.dumps(payload).encode("utf-8"),
                  headers={"Content-Type": "application/json",
                           "User-Agent": "AsadSave"},
                  method="POST")
    with urlopen(req, timeout=timeout) as resp:
        return _json.loads(resp.read().decode("utf-8"))


def register_and_check(user_id, platform="windows", app_version="",
                       device="", opener=None, timeout=8, now=None):
    """User ID backend par register karo (Owner Panel mein nazar aye)
    aur wahi jawab se plan state le lo. Network fail par PlanCheckError.
    """
    if not is_valid_user_id(user_id):
        raise PlanCheckError("User ID format ghalat hai")
    payload = {"user_id": user_id.strip().upper(), "platform": platform,
               "app_version": app_version, "device": device}
    try:
        data = (opener or _default_opener)(
            BACKEND_URL + "/api/register", payload, timeout)
    except PlanCheckError:
        raise
    except Exception as e:
        raise PlanCheckError(f"Backend se rabta nahi hua: {e}") from e
    return normalize_plan_response(data, now=now)


def plan_label(state):
    """User ko dikhane wali saaf line, masalan 'Plan: 4K Active — expiry 19 Jan 2027'."""
    if not state or state.get("effective_plan") == "FREE":
        if state and state.get("status") == "expired":
            return "Plan: Free (Paid plan expire ho gaya hai)"
        return "Plan: Free (1080p tak + MP3)"
    expiry_dt = _parse_iso(state.get("expires_at"))
    expiry = expiry_dt.strftime("%d %b %Y") if expiry_dt else "—"
    return f"Plan: {state['effective_plan']} Active — expiry {expiry}"
