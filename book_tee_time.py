"""
BRS Golf Tee Time Booker - Druids Heath
----------------------------------------
Logs in to BRS, finds your preferred tee time on a given date, and books it.

Usage:
    python book_tee_time.py --date 2026-05-17
    python book_tee_time.py --date 2026-05-17 --time 08:04
    python book_tee_time.py --date 2026-05-17 --dry-run

Credentials are loaded from .env (never commit that file to GitHub).
"""

import os
import re
import sys
import argparse
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────
BASE_URL        = os.getenv("BRS_BASE_URL", "https://members.brsgolf.com/druidsheath")
USERNAME        = os.getenv("BRS_USERNAME")
PASSWORD        = os.getenv("BRS_PASSWORD")
PLAYER_ID       = os.getenv("BRS_PLAYER_ID")          # your numeric BRS golfer ID
DEFAULT_TIME    = os.getenv("BRS_PREFERRED_TIME", "08:04")

# Fallback times to try if the preferred slot is taken (in priority order)
FALLBACK_TIMES  = ["08:12", "07:56", "08:20", "07:48", "08:28"]
# ─────────────────────────────────────────────────────────────────────────────


def validate_config():
    missing = [k for k, v in {
        "BRS_USERNAME": USERNAME,
        "BRS_PASSWORD": PASSWORD,
        "BRS_PLAYER_ID": PLAYER_ID,
    }.items() if not v]
    if missing:
        print(f"❌  Missing required env vars: {', '.join(missing)}")
        print("    Copy .env.example to .env and fill in your details.")
        sys.exit(1)


def login(session: requests.Session) -> bool:
    """Fetch CSRF token from login page, then POST credentials."""
    print("🔐  Logging in...")

    login_url = f"{BASE_URL}/login"
    page = session.get(login_url)
    page.raise_for_status()

    # Extract hidden form token
    match = re.search(r'name="login_form\[_token\]"\s+value="([^"]+)"', page.text)
    if not match:
        print("❌  Could not find login form token. BRS may have changed their page structure.")
        return False
    token = match.group(1)

    payload = {
        "login_form[username]": USERNAME,
        "login_form[password]": PASSWORD,
        "login_form[_token]":   token,
    }
    resp = session.post(login_url, data=payload, allow_redirects=True)

    # If we're redirected away from /login we're in
    if "/login" not in resp.url:
        print(f"✅  Logged in successfully.")
        return True

    # Check for obvious error text
    if "invalid" in resp.text.lower() or "incorrect" in resp.text.lower():
        print("❌  Login failed — check your username and password in .env")
    else:
        print("❌  Login failed — still on login page after POST.")
    return False


def get_tee_sheet(session: requests.Session, date_str: str) -> dict:
    """Fetch the tee sheet JSON for a given date (YYYY-MM-DD)."""
    epoch_ms = int(datetime.now().timestamp() * 1000)
    url = f"{BASE_URL}/tee-sheet/data/1/{date_str}?_={epoch_ms}"
    print(f"📋  Fetching tee sheet for {date_str}...")
    resp = session.get(url)
    resp.raise_for_status()
    return resp.json()


def find_available_slot(tee_sheet: dict, preferred_time: str, fallbacks: list) -> tuple:
    """
    Return (time_str, tee_info) for the first available bookable slot,
    trying preferred_time first then fallbacks.
    Returns (None, None) if nothing is available.
    """
    times_to_try = [preferred_time] + fallbacks
    sheet_times = tee_sheet.get("times", {})

    for t in times_to_try:
        slot = sheet_times.get(t)
        if not slot:
            continue
        tee_info = slot.get("tee_time", {})
        if tee_info.get("bookable"):
            participants = tee_info.get("participants", [])
            free_spots = sum(1 for p in participants if not p.get("name"))
            total = len(participants)
            print(f"   {t}: bookable ✓  participants={total}  free spots={free_spots}")
            return t, tee_info
        else:
            participants = tee_info.get("participants", [])
            names = [p["name"] for p in participants if p.get("name")]
            print(f"   {t}: not bookable  booked by: {', '.join(names) if names else '—'}")

    return None, None


def book_slot(session: requests.Session, date_str: str, time_str: str, tee_info: dict, dry_run: bool) -> bool:
    """POST a booking for the given slot."""
    if dry_run:
        print(f"\n🏌️  DRY RUN — would book {time_str} on {date_str} (no request sent)")
        return True

    # The booking endpoint follows the same pattern as the tee sheet
    # slot_id is typically in tee_info; fall back to constructing from time
    slot_id = tee_info.get("id") or tee_info.get("slot_id")

    booking_url = f"{BASE_URL}/tee-sheet/book"
    payload = {
        "date":    date_str,
        "time":    time_str,
        "slot_id": slot_id,
        "players": [PLAYER_ID],
    }

    print(f"\n🏌️  Booking {time_str} on {date_str}...")
    resp = session.post(booking_url, json=payload)

    if resp.status_code == 200:
        data = resp.json()
        if data.get("success") or data.get("status") == "ok":
            print(f"✅  Booked! {time_str} on {date_str}")
            return True
        else:
            print(f"⚠️  Server responded but booking may have failed: {data}")
            return False
    else:
        print(f"❌  Booking request failed (HTTP {resp.status_code})")
        print(f"    Response: {resp.text[:300]}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Book a BRS Golf tee time at Druids Heath")
    parser.add_argument("--date",    required=True,  help="Date to book in YYYY-MM-DD format, e.g. 2026-05-17")
    parser.add_argument("--time",    default=None,   help="Preferred tee time, e.g. 08:04 (overrides .env setting)")
    parser.add_argument("--dry-run", action="store_true", help="Check availability but don't actually book")
    args = parser.parse_args()

    # Validate date format
    try:
        datetime.strptime(args.date, "%Y-%m-%d")
    except ValueError:
        print("❌  Date must be in YYYY-MM-DD format, e.g. 2026-05-17")
        sys.exit(1)

    validate_config()

    preferred_time = args.time or DEFAULT_TIME
    print(f"\n{'='*50}")
    print(f"  BRS Tee Time Booker — Druids Heath")
    print(f"  Date:      {args.date}")
    print(f"  Preferred: {preferred_time}")
    print(f"  Dry run:   {args.dry_run}")
    print(f"{'='*50}\n")

    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})

    if not login(session):
        sys.exit(1)

    tee_sheet = get_tee_sheet(session, args.date)

    print(f"\n🔍  Checking availability (preferred: {preferred_time}, fallbacks: {FALLBACK_TIMES}):")
    time_str, tee_info = find_available_slot(tee_sheet, preferred_time, FALLBACK_TIMES)

    if not time_str:
        print(f"\n😞  No available slots found for {args.date} in your preferred window.")
        print("    Try adjusting FALLBACK_TIMES in the script or book manually.")
        sys.exit(1)

    print(f"\n🎯  Best available slot: {time_str}")
    book_slot(session, args.date, time_str, tee_info, args.dry_run)


if __name__ == "__main__":
    main()
