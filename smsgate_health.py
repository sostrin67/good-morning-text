#!/usr/bin/env python3
"""
SMSGate Health Check
Runs at 5:50 AM — alerts via Telegram if the SMS gateway is unreachable.
"""

import requests
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
CONFIG_FILE = SCRIPT_DIR / "config.env"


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


def send_telegram(config, message):
    url = f"https://api.telegram.org/bot{config['TELEGRAM_BOT_TOKEN']}/sendMessage"
    requests.post(url, json={"chat_id": config["TELEGRAM_CHAT_ID"], "text": message}, timeout=10)


def main():
    config = load_config()

    # Use the devices endpoint as a lightweight health check
    check_url = config["SMSGATE_URL"].replace("/message", "/devices")

    try:
        resp = requests.get(
            check_url,
            auth=(config["SMSGATE_USERNAME"], config["SMSGATE_PASSWORD"]),
            timeout=10,
        )
        if resp.status_code == 200:
            devices = resp.json()
            if not devices:
                send_telegram(config, "⚠️ SMSGate: No devices registered. GM texts may fail at 6:00 AM.")
            # else: all good, stay quiet
        else:
            send_telegram(config, f"⚠️ SMSGate: Health check returned status {resp.status_code}. GM texts may fail at 6:00 AM.")
    except Exception as e:
        send_telegram(config, f"🚨 SMSGate is unreachable! GM texts will fail at 6:00 AM.\nError: {e}")


if __name__ == "__main__":
    main()
