#!/usr/bin/env python3
"""
GM Text — Automated Good Morning SMS
Sends a daily good morning text with an inspirational quote to each contact,
then confirms via Telegram.

Supports two SMS providers:
  - smsgate  (Android, free) — set SMS_PROVIDER=smsgate in config.env
  - twilio   (any phone, paid) — set SMS_PROVIDER=twilio in config.env

No-repeat tracking (added 2026-05-19):
  - Curated pools (daughter openers, Susan openers, recovery verses) never send
    the same line twice within a cycle. When a pool exhausts, a Telegram alert
    fires, history for that pool resets, and the next pick comes from the full
    pool again. Time to refresh the batch.
  - The shared daily ZenQuote retries up to 5 times if the API returns one we've
    already sent. After 5 dupes in a row, accept the latest fetch and fire an
    alert.
  - State lives in gm_text_state.json (gitignored).
"""

import hashlib
import json
import random
import sys
import requests
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
CONFIG_FILE = SCRIPT_DIR / "config.env"
CONTACTS_FILE = SCRIPT_DIR / "contacts.txt"
SHARED_QUOTES_FILE = SCRIPT_DIR / "curated_quotes_shared.json"
RECOVERY_VERSES_FILE = SCRIPT_DIR / "curated_verses_recovery.json"
TAO_POOH_FILE = SCRIPT_DIR / "curated_tao_pooh.json"
PSALMS_FILE = SCRIPT_DIR / "curated_psalms.json"
NT_VERSES_FILE = SCRIPT_DIR / "curated_nt.json"
SUSAN_LOVE_LINES_FILE = SCRIPT_DIR / "curated_love_lines_susan.json"
STATE_FILE = SCRIPT_DIR / "gm_text_state.json"
LAST_SEND_FILE = SCRIPT_DIR / "last_send.json"  # batch record for delivery verification

QUOTE_RETRY_LIMIT = 5  # how many ZenQuote fetches we'll try before accepting a repeat


# ---------- config / contacts ----------

def load_config():
    config = {}
    with open(CONFIG_FILE) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, _, value = line.partition("=")
            config[key.strip()] = value.strip()
    return config


def load_contacts():
    """Parse contacts.txt — supports up to 5 columns:
    Name, Number, [custom_message], [suffix], [quote_source]
    quote_source: empty/zenquotes (default), "bible_recovery" (KJV verses),
    "tao_pooh" (Tao of Pooh quotes), "susan_hybrid", "daughter_hybrid".
    """
    contacts = []
    with open(CONTACTS_FILE) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(",", 4)
            if len(parts) >= 2:
                name = parts[0].strip()
                number = parts[1].strip()
                custom = parts[2].strip() if len(parts) >= 3 else None
                suffix = parts[3].strip() if len(parts) >= 4 else None
                quote_source = parts[4].strip().lower() if len(parts) >= 5 else None
                contacts.append((name, number, custom or None, suffix or None, quote_source or None))
    return contacts


# ---------- no-repeat state ----------

def load_state():
    """Load send history. Shape:
    {
      "openers": { "<key>": ["line1", ...] },   # exact opener string
      "verses":  { "<key>": ["ref1", ...] },    # KJV reference
      "quotes":  ["<hash>", ...]                # md5 of "quote|author"
    }
    Missing/corrupt file → return empty defaults (fail-safe so the send still runs).
    """
    try:
        return json.loads(STATE_FILE.read_text())
    except Exception:
        return {"openers": {}, "verses": {}, "quotes": []}


def save_state(state):
    try:
        STATE_FILE.write_text(json.dumps(state, indent=1, ensure_ascii=False))
    except Exception as e:
        print(f"Warning: could not save state ({e})")


def pick_without_repeat(category, key, items, item_id_fn, state, config, alert_label):
    """Pick an item from `items` whose id isn't already in state[category][key].
    On exhaustion: fire a Telegram alert, recycle that pool's history, then pick
    from the full pool. Updates state in place and persists it on every call.
    """
    bucket = state.setdefault(category, {}).setdefault(key, [])
    used_ids = set(bucket)
    available = [x for x in items if item_id_fn(x) not in used_ids]
    if not available:
        send_telegram(
            config,
            f"⚠️ GM Text: pool '{alert_label}' exhausted ({len(items)} items used). "
            "Recycling history so the send doesn't fail. Time to refresh the batch.",
        )
        bucket.clear()
        available = list(items)
    pick = random.choice(available)
    bucket.append(item_id_fn(pick))
    save_state(state)
    return pick


# ---------- content fetchers ----------

def fetch_quote(state, config):
    """Daily shared quote.

    Primary source (added 2026-06-15): a large local curated bank
    (curated_quotes_shared.json). One quote per day, no repeats until the whole
    bank is used, then it recycles with a Telegram alert. This replaced the
    ZenQuotes API, which recycled a small popular set and caused repeats.

    Fallback: if the bank file is missing/empty/corrupt, fall back to the old
    ZenQuotes API path so the morning send never fails.
    """
    try:
        data = json.loads(SHARED_QUOTES_FILE.read_text())
        items = data["quotes"]
        if items:
            q = pick_without_repeat(
                "shared_quotes", "all", items,
                lambda x: hashlib.md5(f"{x['q']}|{x['a']}".encode("utf-8")).hexdigest(),
                state, config, alert_label="shared_quotes",
            )
            # Also record in the legacy flat "quotes" hash list so a future
            # switch back to the API won't immediately repeat a bank quote.
            qid = hashlib.md5(f"{q['q']}|{q['a']}".encode("utf-8")).hexdigest()
            if qid not in state.setdefault("quotes", []):
                state["quotes"].append(qid)
                save_state(state)
            return q["q"], q["a"]
    except Exception as e:
        print(f"Warning: shared quote bank unavailable ({e}), falling back to ZenQuotes API")

    return fetch_quote_zenquotes(state, config)


def fetch_quote_zenquotes(state, config):
    """Legacy daily shared ZenQuote, with retry if we've already sent the quote.
    Up to QUOTE_RETRY_LIMIT API attempts looking for a novel quote. After that,
    accept the latest fetch and alert. Falls back to a hardcoded line if all
    API attempts fail (network). Kept as a fallback for fetch_quote().
    """
    seen = set(state.setdefault("quotes", []))
    last = None  # tuple (quote, author, qid) of the most recent successful fetch
    for attempt in range(QUOTE_RETRY_LIMIT):
        try:
            resp = requests.get("https://zenquotes.io/api/random", timeout=10)
            resp.raise_for_status()
            data = resp.json()[0]
            q, a = data["q"], data["a"]
            qid = hashlib.md5(f"{q}|{a}".encode("utf-8")).hexdigest()
            last = (q, a, qid)
            if qid not in seen:
                state["quotes"].append(qid)
                save_state(state)
                return q, a
            # else: dupe, retry
        except Exception as e:
            print(f"Warning: quote fetch attempt {attempt + 1} failed ({e})")

    # Either we got QUOTE_RETRY_LIMIT dupes in a row, or all attempts errored.
    if last is not None:
        q, a, qid = last
        if qid not in seen:
            state["quotes"].append(qid)
            save_state(state)
        send_telegram(
            config,
            f"⚠️ GM Text: ZenQuote returned {QUOTE_RETRY_LIMIT} already-sent quotes in a row. "
            "Using the latest one. Consider rotating the quote source.",
        )
        return q, a
    print("Warning: all quote fetches failed, using fallback")
    return "Do what you can, with what you have, where you are.", "Theodore Roosevelt"


def fetch_recovery_verse(name, state, config):
    """Pick a KJV verse without repeats. Tracked per recipient name."""
    try:
        data = json.loads(RECOVERY_VERSES_FILE.read_text())
        items = data["verses"]
        v = pick_without_repeat(
            "verses", name.strip().lower(), items,
            lambda x: x["ref"], state, config,
            alert_label=f"verses/{name}",
        )
        return v["text"], v["ref"]
    except Exception as e:
        print(f"Warning: recovery verse fetch failed ({e}), using fallback")
        return ("My grace is sufficient for thee: for my strength is made perfect in weakness.",
                "2 Corinthians 12:9")


def fetch_tao_pooh_quote(name, state, config):
    """Pick a Tao of Pooh quote without repeats. Tracked per recipient name."""
    try:
        data = json.loads(TAO_POOH_FILE.read_text())
        items = data["verses"]
        v = pick_without_repeat(
            "tao_pooh", name.strip().lower(), items,
            lambda x: x["ref"], state, config,
            alert_label=f"tao_pooh/{name}",
        )
        return v["text"], v["ref"]
    except Exception as e:
        print(f"Warning: Tao of Pooh quote fetch failed ({e}), using fallback")
        return ("Things just happen in the right way, at the right time.",
                "The Tao of Pooh")


def fetch_psalm(name, state, config):
    """Pick a KJV Psalm passage without repeats. Tracked per recipient name.
    Mirrors fetch_recovery_verse but reads the Psalm pool (curated_psalms.json)."""
    try:
        data = json.loads(PSALMS_FILE.read_text())
        items = data["verses"]
        v = pick_without_repeat(
            "psalm", name.strip().lower(), items,
            lambda x: x["ref"], state, config,
            alert_label=f"psalm/{name}",
        )
        return v["text"], v["ref"]
    except Exception as e:
        print(f"Warning: Psalm fetch failed ({e}), using fallback")
        return ("This is the day which the LORD hath made; we will rejoice and be glad in it.",
                "Psalm 118:24")


def fetch_nt_verse(name, state, config):
    """Pick a New Testament KJV verse without repeats. Tracked per recipient name.
    Mirrors fetch_recovery_verse but reads the NT-only pool (curated_nt.json) — used
    for Vinny so his verses never overlap with Steve's daily Psalm."""
    try:
        data = json.loads(NT_VERSES_FILE.read_text())
        items = data["verses"]
        v = pick_without_repeat(
            "nt_verses", name.strip().lower(), items,
            lambda x: x["ref"], state, config,
            alert_label=f"nt_verses/{name}",
        )
        return v["text"], v["ref"]
    except Exception as e:
        print(f"Warning: NT verse fetch failed ({e}), using fallback")
        return ("I can do all things through Christ which strengtheneth me.",
                "Philippians 4:13")


def fetch_susan_love_line(state, config):
    """Pick a Susan opener without repeats."""
    try:
        data = json.loads(SUSAN_LOVE_LINES_FILE.read_text())
        items = data["lines"]
        return pick_without_repeat(
            "openers", "susan", items,
            lambda x: x, state, config,
            alert_label="openers/susan",
        )
    except Exception as e:
        print(f"Warning: Susan love line fetch failed ({e}), using fallback")
        return "Just thinking about you over here."


def fetch_daughter_love_line(name, state, config):
    """Pick a daughter opener without repeats. File resolved by lowercased name."""
    key = name.strip().lower()
    path = SCRIPT_DIR / f"curated_love_lines_{key}.json"
    try:
        data = json.loads(path.read_text())
        items = data["lines"]
        return pick_without_repeat(
            "openers", key, items,
            lambda x: x, state, config,
            alert_label=f"openers/{key}",
        )
    except Exception as e:
        print(f"Warning: {name} love line fetch failed ({e}), using fallback")
        return "Thinking about you this morning."


# ---------- senders ----------

def send_sms(config, number, message):
    """Send one SMS. Returns the provider's message id (str) for delivery
    tracking, or None if the provider/response doesn't expose one."""
    provider = config.get("SMS_PROVIDER", "smsgate").lower()

    if provider == "twilio":
        url = f"https://api.twilio.com/2010-04-01/Accounts/{config['TWILIO_ACCOUNT_SID']}/Messages.json"
        resp = requests.post(
            url,
            data={"From": config["TWILIO_FROM_NUMBER"], "To": number, "Body": message},
            auth=(config["TWILIO_ACCOUNT_SID"], config["TWILIO_AUTH_TOKEN"]),
            timeout=15,
        )
        resp.raise_for_status()
        try:
            return resp.json().get("sid")
        except Exception:
            return None
    else:
        resp = requests.post(
            config["SMSGATE_URL"],
            json={"textMessage": {"text": message}, "phoneNumbers": [number]},
            auth=(config["SMSGATE_USERNAME"], config["SMSGATE_PASSWORD"]),
            timeout=15,
        )
        resp.raise_for_status()
        try:
            return resp.json().get("id")
        except Exception:
            return None


def send_telegram(config, message):
    token = config.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = config.get("TELEGRAM_CHAT_ID", "")
    if not token or token == "your_telegram_bot_token_here":
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        requests.post(url, json={"chat_id": chat_id, "text": message}, timeout=10)
    except Exception as e:
        print(f"Warning: Telegram alert failed ({e})")


# ---------- main ----------

def main():
    config = load_config()
    contacts = load_contacts()
    state = load_state()

    if not contacts:
        print("No contacts found in contacts.txt")
        sys.exit(1)

    # Pre-fetch the daily ZenQuote once (shared across all default-source contacts)
    quote, author = fetch_quote(state, config)
    now = datetime.now().strftime("%I:%M %p").lstrip("0")

    sent = []
    failed = []
    dispatched = []  # {name, number, message_id} for delivery tracking

    for name, number, custom, suffix, quote_source in contacts:
        if custom:
            message = custom
        elif quote_source == "bible_recovery":
            # Per-contact recovery verse (different verse for each bible_recovery contact)
            verse, ref = fetch_recovery_verse(name, state, config)
            message = f"Good morning, {name}! 🌅\n\n\"{verse}\"\n— {ref}"
            if suffix:
                message += f"\n\n{suffix}"
        elif quote_source == "tao_pooh":
            # Per-contact Tao of Pooh quote (different quote for each tao_pooh contact)
            verse, _ref = fetch_tao_pooh_quote(name, state, config)
            message = f"Good morning, {name}! 🌅\n\n\"{verse}\"\n— The Tao of Pooh"
            if suffix:
                message += f"\n\n{suffix}"
        elif quote_source == "psalm":
            # Per-contact daily Psalm (KJV) instead of the shared quote
            verse, ref = fetch_psalm(name, state, config)
            message = f"Good morning, {name}! 🌅\n\n\"{verse}\"\n— {ref}"
            if suffix:
                message += f"\n\n{suffix}"
        elif quote_source == "bible_nt":
            # Per-contact New Testament KJV verse (Vinny — NT-only, no Psalm overlap with Steve)
            verse, ref = fetch_nt_verse(name, state, config)
            message = f"Good morning, {name}! 🌅\n\n\"{verse}\"\n— {ref}"
            if suffix:
                message += f"\n\n{suffix}"
        elif quote_source == "susan_hybrid":
            # Personal love opener + daily ZenQuote + locked Scott sign-off
            opener = fetch_susan_love_line(state, config)
            message = f"{opener} ☀️\n\n\"{quote}\"\n— {author}\n\nLove you. — Scott"
        elif quote_source == "daughter_hybrid":
            # Per-daughter love opener + daily ZenQuote + locked Scott sign-off
            opener = fetch_daughter_love_line(name, state, config)
            message = f"{opener} ☀️\n\n\"{quote}\"\n— {author}\n\nLove you. — Scott"
        else:
            message = f"Good morning, {name}! 🌅\n\n\"{quote}\"\n— {author}"
            if suffix:
                message += f"\n\n{suffix}"
        try:
            message_id = send_sms(config, number, message)
            print(f"✓ Sent to {name} ({number})")
            sent.append(name)
            dispatched.append({"name": name, "number": number, "message_id": message_id})
        except Exception as e:
            print(f"✗ Failed: {name} ({number}): {e}")
            failed.append(f"{name} ({number})")

    # Record this batch so check_delivery.py can verify actual delivery on the phone.
    try:
        LAST_SEND_FILE.write_text(json.dumps({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "sent_at": datetime.now().isoformat(timespec="seconds"),
            "provider": config.get("SMS_PROVIDER", "smsgate").lower(),
            "messages": dispatched,
        }, indent=1, ensure_ascii=False))
    except Exception as e:
        print(f"Warning: could not write last_send.json ({e})")

    total = len(contacts)
    if failed:
        tg_msg = (
            f"⚠️ GM texts: {len(sent)}/{total} sent at {now}\n"
            f"Failed: {', '.join(failed)}\n"
            f'Quote: "{quote}" — {author}'
        )
    else:
        tg_msg = (
            f"GM texts sent ✅\n"
            f"Sent to {len(sent)} contact{'s' if len(sent) != 1 else ''} at {now}\n"
            f'Quote: "{quote}" — {author}'
        )

    send_telegram(config, tg_msg)
    print(tg_msg)


if __name__ == "__main__":
    main()
