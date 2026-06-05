#!/usr/bin/env python3
"""
GM Text — Delivery verification (added 2026-05-22)

The 6am send (gm_text.py) only confirms the sms-gate.app *cloud* accepted each
message. Actual delivery happens later on the Android phone running the gateway
app. A message can be accepted by the cloud and then silently fail to leave the
phone (stuck outbox, carrier reject, app offline) — invisible to the send log.

This script reads last_send.json (written by gm_text.py), polls the gateway for
each message's real delivery state, and fires a Telegram alert listing anyone
who didn't get their text. Run it a few minutes after the 6am send via cron.

Limitation: this catches MISSES (Failed / never-delivered). It cannot detect
device-side DUPLICATES — when the cloud re-pushes a job the phone already sent,
the API still shows a single Delivered message. Duplicate suppression is a
gateway/app-side concern, not something the status API exposes.

Provider support: smsgate (active). Twilio is skipped with a notice — its
status lookup uses a different endpoint and isn't wired up yet.
"""

import json
import sys
import time

import requests

import gm_text as g

# Treat these as final. "Sent" = handed to carrier but no delivery report yet;
# we keep polling through the window hoping it flips to Delivered.
TERMINAL_OK = {"Delivered"}
TERMINAL_FAIL = {"Failed"}

# States that count as a successful send at final classification. Many carriers
# are slow to return a delivery receipt (or never send one), leaving messages
# stuck at "Sent" forever. "Sent" means the message left the phone and was handed
# to the carrier, so we treat it as OK and do NOT alert on it. We still alert on
# "Failed" (real failure) and "Pending" (stuck in the phone outbox — the original
# reason this check exists), plus unknowns / lookup errors / missing message ids.
OK_STATES = {"Delivered", "Sent"}
POLL_ATTEMPTS = 8        # number of status checks per run
POLL_INTERVAL = 15       # seconds between checks (8 * 15 = up to 2 min window)


def status_url(config, message_id):
    base = config["SMSGATE_URL"].rsplit("/message", 1)[0]
    return f"{base}/message/{message_id}"


def get_state(config, message_id, auth):
    """Return (overall_state, recipient_state) for a message id, or (None, None)."""
    try:
        r = requests.get(status_url(config, message_id), auth=auth, timeout=15)
        r.raise_for_status()
        body = r.json()
        overall = body.get("state")
        recips = body.get("recipients") or []
        recip_state = recips[0].get("state") if recips else overall
        return overall, recip_state
    except Exception as e:
        return None, f"lookup-error: {e}"


def main():
    config = g.load_config()

    if config.get("SMS_PROVIDER", "smsgate").lower() == "twilio":
        print("Twilio provider — delivery check not implemented, skipping.")
        return

    try:
        record = json.loads(g.LAST_SEND_FILE.read_text())
    except Exception as e:
        print(f"No last_send.json to verify ({e}).")
        return

    messages = [m for m in record.get("messages", []) if m.get("message_id")]
    no_id = [m for m in record.get("messages", []) if not m.get("message_id")]
    if not messages:
        print("No message ids to verify.")
        return

    auth = (config["SMSGATE_USERNAME"], config["SMSGATE_PASSWORD"])

    # pending = message ids we haven't resolved yet
    pending = {m["message_id"]: m for m in messages}
    results = {}  # message_id -> recipient_state

    for _ in range(POLL_ATTEMPTS):
        if not pending:
            break
        for mid in list(pending):
            overall, recip_state = get_state(config, mid, auth)
            state = recip_state or overall
            if overall in TERMINAL_OK or overall in TERMINAL_FAIL:
                results[mid] = state
                del pending[mid]
        if pending:
            time.sleep(POLL_INTERVAL)

    # anything still pending after the window = unconfirmed (treat as a miss)
    for mid, m in pending.items():
        overall, recip_state = get_state(config, mid, auth)
        results[mid] = recip_state or overall or "Unknown"

    delivered, problems = [], []
    for m in messages:
        st = results.get(m["message_id"], "Unknown")
        if st in OK_STATES:
            delivered.append(m["name"])
        else:
            problems.append(f"{m['name']} ({m['number']}): {st}")
    for m in no_id:
        problems.append(f"{m['name']} ({m['number']}): no message id (send may have errored)")

    total = len(messages) + len(no_id)
    summary = f"{len(delivered)}/{total} delivered"
    print(f"GM Text delivery check ({record.get('date','?')}): {summary}")
    for p in problems:
        print("  ⚠️", p)

    if problems:
        g.send_telegram(
            config,
            "⚠️ GM Text delivery problem ({}):\n{}\n\nThese did NOT confirm delivery on the phone. "
            "Check the sms-gate app outbox.".format(summary, "\n".join(f"• {p}" for p in problems)),
        )
    else:
        # Quiet success: log only, no Telegram noise.
        print("All GM texts confirmed delivered. No alert sent.")


if __name__ == "__main__":
    main()
