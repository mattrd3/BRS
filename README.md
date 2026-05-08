# BRS Tee Time Booker — Druids Heath

Automates tee time booking on the BRS Golf system.

## Setup (one time)

### 1. Install Python
You need Python 3.8+. Check with:
```
python --version
```
Download from https://python.org if needed.

### 2. Install dependencies
```
pip install -r requirements.txt
```

### 3. Create your .env file
```
cp .env.example .env
```
Then open `.env` and fill in:
- `BRS_PASSWORD` — your BRS password
- `BRS_PLAYER_ID` — your numeric BRS golfer ID (see below)

> ⚠️ Never commit `.env` to GitHub — it's already in `.gitignore`

### 4. Find your BRS Player ID
Your player ID is a numeric ID BRS uses internally. To find it:
1. Log in to https://members.brsgolf.com/druidsheath in Chrome
2. Open DevTools (F12) → Network tab
3. Make a booking manually and watch the requests
4. Look for a request to `/tee-sheet/` — your player ID will appear in the request payload
Alternatively, it may be visible in your profile URL when logged in.

---

## Usage

### Check availability + book
```
python book_tee_time.py --date 2026-05-17
```

### Specify a different time
```
python book_tee_time.py --date 2026-05-17 --time 08:20
```

### Dry run (check availability without booking)
```
python book_tee_time.py --date 2026-05-17 --dry-run
```

---

## How it works

1. Logs in to BRS using your credentials
2. Fetches the tee sheet for the requested date
3. Tries your preferred time (08:04 by default), then fallback times in order
4. Books the first available slot

### Fallback times
If 08:04 is taken, it will try (in order):
- 08:12, 07:56, 08:20, 07:48, 08:28

You can edit `FALLBACK_TIMES` in `book_tee_time.py` to change these.

---

## Notes

- **Change your password** after setting this up (use a new password in .env)
- The booking endpoint may need adjusting depending on how Druids Heath's BRS instance responds — run `--dry-run` first to verify login and availability work correctly before attempting a real booking
- BRS occasionally changes their page structure; if login stops working check the form field names in the login page source
