# CLAUDE.md

This file tells Claude Code what this project does so it can help you without needing a long explanation.

## What This Does

This project sends a personalized good morning text to everyone on your contact list every day at 6 AM. Each person gets a random inspirational quote. The script supports two SMS providers: sms-gate.app (Android, free) or Twilio (any phone, paid). Optionally, it sends a Telegram message when done confirming delivery.

## Running the Scripts

**Windows:**
```
python gm_text.py
```

**Mac / Linux:**
```
python3 gm_text.py
```

Run this manually first to test it before setting up the schedule.

## SMS Providers

Set `SMS_PROVIDER` in `config.env` to one of:
- `smsgate` — Android phone running the SMS Gateway app (free). Needs `SMSGATE_URL`, `SMSGATE_USERNAME`, `SMSGATE_PASSWORD`.
- `twilio` — Twilio API (~$0.008/text). Needs `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`.

## Files

| File | What it does |
|---|---|
| `gm_text.py` | Main script — sends the morning texts |
| `smsgate_health.py` | Health check — alerts via Telegram if smsgate is unreachable |
| `config.env` | Your credentials (never commit this) |
| `contacts.txt` | Your contact list (never commit this) |
| `config.env.template` | Safe example of what config.env should look like |
| `contacts.txt.template` | Safe example of what contacts.txt should look like |

## contacts.txt Format

One contact per line:
```
Name,+1XXXXXXXXXX[,custom message[,suffix]]
```

- **Name only + number**: gets the daily quote
- **With custom message** (3rd column): uses that message instead of the quote
- **With suffix** (4th column): adds a line after the quote (e.g., "love you")

```
Alice,+15555550100
Bob,+15555550101,,Have a great day!
Carol,+15555550102,Good morning Carol! I love you.
David,+15555550103,,love you
```

Lines starting with `#` are ignored.

## Scheduling

- **Windows**: Use Task Scheduler. Set it to run `python gm_text.py` daily at 6:00 AM. Check the README for step-by-step instructions.
- **Mac**: Use launchd or cron. See the README for setup.
- **Health check**: Schedule `smsgate_health.py` at 5:50 AM (10 minutes before texts go out).

## Important

- `config.env` and `contacts.txt` are in `.gitignore` — they will NOT be committed to GitHub. Good. Keep it that way.
- Don't share `config.env` with anyone — it has your SMS gateway password.

## Using Claude Code to Customize

You can ask Claude in plain English to make changes. Examples:

- "Add a new contact named Mike with number +15551234567"
- "I want to skip sending texts on Sundays"
- "Change the greeting from 'Good morning' to 'Rise and shine'"
- "The script failed with this error — what do I do? [paste the error]"
- "Can you make it log to a file so I can check what happened?"

Claude will read the actual code and make the change. You don't need to know Python.
