#!/usr/bin/env python3
"""
GM Text — Automated Good Morning SMS
Sends a daily good morning text with an inspirational quote to each contact,
then confirms via Telegram.

Supports two SMS providers:
  - smsgate  (Android, free) — set SMS_PROVIDER=smsgate in config.env
  - twilio   (any phone, paid) — set SMS_PROVIDER=twilio in config.env
"""

import sys
import requests
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
CONFIG_FILE = SCRIPT_DIR / "config.env"
CONTACTS_FILE = SCRIPT_DIR / "contacts.txt"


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
    contacts = []
    with open(CONTACTS_FILE) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(",", 3)
            if len(parts) >= 2:
                name = parts[0].strip()
                number = parts[1].strip()
                custom = parts[2].strip() if len(parts) >= 3 else None
                suffix = parts[3].strip() if len(parts) == 4 else None
                contacts.append((name, number, custom or None, suffix or None))
    return contacts


def fetch_quote():
    # Fetches a random inspirational quote from ZenQuotes (free, no key required).
    # To send something different — fun facts, jokes, affirmations, etc. — swap out
    # this function. See the "Customize What Gets Sent" section in README.md.
    try:
        resp = requests.get("https://zenquotes.io/api/random", timeout=10)
        resp.raise_for_status()
        data = resp.json()[0]
        return data["q"], data["a"]
    except Exception as e:
        print(f"Warning: quote fetch failed ({e}), using fallback")
        return "Do what you can, with what you have, where you are.", "Theodore Roosevelt"


def send_sms(config, number, message):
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
    else:
        resp = requests.post(
            config["SMSGATE_URL"],
            json={"textMessage": {"text": message}, "phoneNumbers": [number]},
            auth=(config["SMSGATE_USERNAME"], config["SMSGATE_PASSWORD"]),
            timeout=15,
        )
        resp.raise_for_status()


def send_telegram(config, message):
    token = config.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = config.get("TELEGRAM_CHAT_ID", "")
    if not token or token == "your_telegram_bot_token_here":
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    requests.post(url, json={"chat_id": chat_id, "text": message}, timeout=10)


def main():
    config = load_config()
    contacts = load_contacts()

    if not contacts:
        print("No contacts found in contacts.txt")
        sys.exit(1)

    quote, author = fetch_quote()
    now = datetime.now().strftime("%I:%M %p").lstrip("0")

    sent = []
    failed = []

    for name, number, custom, suffix in contacts:
        if custom:
            message = custom
        else:
            message = f"Good morning, {name}! 🌅\n\n\"{quote}\"\n— {author}"
            if suffix:
                message += f"\n\n{suffix}"
        try:
            send_sms(config, number, message)
            print(f"✓ Sent to {name} ({number})")
            sent.append(name)
        except Exception as e:
            print(f"✗ Failed: {name} ({number}): {e}")
            failed.append(f"{name} ({number})")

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
