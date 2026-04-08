# Good Morning Text

Every morning at 6 AM, your computer sends a personalized text to everyone on your list. By default it includes a random inspirational quote — but you can swap that out for anything you want (see [Customize What Gets Sent](#customize-what-gets-sent)). You get a Telegram confirmation when it's done (optional).

No subscription fees (unless you use Twilio). No servers required. Just Python, a contact list, and a way to send texts.

---

## How Texts Get Sent

You need a way to send SMS from a script. There are two options:

| Option | Cost | Phone required |
|---|---|---|
| **SMS Gateway app** (sms-gate.app) | Free | Android phone |
| **Twilio** | ~$0.008/text | Any phone (or none) |

Pick one. You only need to set up one.

---

## What You Need Before You Start

- [ ] A Windows or Mac PC that is on — or can wake up — at 6 AM
- [ ] Python 3 installed
- [ ] **Either:** an Android phone running the SMS Gateway app **or** a Twilio account
- [ ] Optional: a Telegram account (for delivery confirmations)

---

## Step 1: Set Up Your SMS Provider

### Option A — SMS Gateway App (Android, free)

Your Android phone sends the texts. The script just tells it what to send.

1. On your Android phone, open the Play Store and search for **SMS Gateway for Android** (by Artem Kapustin). Install it.
2. Open the app. Tap **Register** or **Cloud Mode**. Create a username and password — write them down.
3. Enable the **Foreground Service** in the app settings. This keeps the app running in the background so it doesn't get killed overnight.
4. Keep your phone plugged in — it needs to be on at 6 AM.
5. To confirm it's working: go to [sms-gate.app](https://sms-gate.app) in a browser, log in, and send a test text to your own number.
6. In `config.env`, set `SMS_PROVIDER=smsgate` and fill in your username and password.

### Option B — Twilio (any phone, paid)

Twilio sends texts from their servers. No phone required — but there's a small cost per message (~$0.008/text in the US).

1. Go to [twilio.com](https://www.twilio.com) and create a free account. You get $15 in free credit to start.
2. From the Twilio Console, get your **Account SID** and **Auth Token**.
3. Go to **Phone Numbers > Manage > Buy a number** and get a US phone number (about $1/month). This is the number your texts will come from.
4. In `config.env`, set `SMS_PROVIDER=twilio` and fill in your Account SID, Auth Token, and the Twilio phone number.

---

## Step 2: Set Up Telegram Notifications (Optional)

Skip this if you don't want a confirmation message after the texts go out.

1. Open Telegram and search for **@BotFather**.
2. Send `/newbot` and follow the prompts. Give it any name you want.
3. BotFather gives you a token — copy it.
4. Start a chat with your new bot (search for it by username and tap Start).
5. Paste this URL into your browser, replacing `YOUR_TOKEN`:
   ```
   https://api.telegram.org/botYOUR_TOKEN/getUpdates
   ```
6. In the response, find `"chat"` → `"id"` — that number is your chat ID.

Save both values for the config step.

---

## Step 3: Install Python (if you haven't)

1. Go to [python.org/downloads](https://www.python.org/downloads/) and download Python 3.
2. **Windows:** During install, check **"Add Python to PATH"** before clicking Install.
3. **Mac:** Python 3 often comes pre-installed. Open Terminal and run `python3 --version` to check.

---

## Step 4: Download This Project

**Option A — with Git:**
```
git clone https://github.com/YOUR_USERNAME/good-morning-text.git
cd good-morning-text
```

**Option B — no Git:**
1. On this GitHub page, click the green **Code** button.
2. Choose **Download ZIP**.
3. Extract it somewhere you'll remember — like `C:\Users\YourName\good-morning-text` or `~/good-morning-text`.

---

## Step 5: Install the One Dependency

Open a terminal, navigate to the project folder, and run:

**Windows:**
```
cd C:\Users\YourName\good-morning-text
pip install requests
```

**Mac:**
```
cd ~/good-morning-text
pip3 install requests
```

---

## Step 6: Set Up config.env

1. In the project folder, copy `config.env.template` and rename the copy to `config.env`.
2. Open `config.env` in any text editor and fill in your values.
3. Set `SMS_PROVIDER` to either `smsgate` or `twilio` depending on which option you chose in Step 1.
4. Fill in the credentials for that provider. You can leave the other provider's fields blank or delete them.
5. If you set up Telegram, fill that in too. If not, leave the placeholder values — it won't break anything.

**Do not share or commit `config.env`** — it contains your credentials. The `.gitignore` in this project already blocks it from being committed.

---

## Step 7: Set Up Your Contact List

1. Copy `contacts.txt.template` and rename the copy to `contacts.txt`.
2. Open it and replace the examples with your real contacts.

**Format:** `Name,+1XXXXXXXXXX`

Phone numbers must include the country code. US numbers start with `+1`.

```
Alice,+15551234567
Bob,+15559876543
```

**Want to send someone a custom message instead of the quote?** Add it as a third column:
```
Mom,+15551234567,Good morning Mom! I love you. Have a great day.
```

**Want to add a personal note after the quote?** Use a fourth column:
```
Alice,+15551234567,,love you
```

Lines starting with `#` are ignored.

---

## Step 8: Test It Manually

Open a terminal, navigate to the project folder, and run:

**Windows:**
```
python gm_text.py
```

**Mac:**
```
python3 gm_text.py
```

You should see `✓ Sent to ...` for each contact. Check your own phone — you should have a text. If Telegram is set up, you'll get a confirmation there too.

---

## Step 9: Schedule It to Run Daily

### Windows — Task Scheduler

1. Press the Windows key, type **Task Scheduler**, and open it.
2. Click **Create Basic Task** in the right panel.
3. Name it `Good Morning Text`. Click **Next**.
4. Choose **Daily**. Click **Next**.
5. Set the start time to **6:00 AM**. Click **Next**.
6. Choose **Start a program**. Click **Next**.
7. In **Program/script**, enter the full path to Python. To find it, run `where python` in Command Prompt:
   ```
   C:\Users\YourName\AppData\Local\Programs\Python\Python312\python.exe
   ```
8. In **Add arguments**, enter the full path to the script:
   ```
   C:\Users\YourName\good-morning-text\gm_text.py
   ```
9. Click **Finish**.

**Important:** Double-click the task, go to the **Conditions** tab, and check **"Wake the computer to run this task"** — otherwise it won't run if your PC is asleep.

Also go to **Settings** and check **"Run task as soon as possible after a scheduled start is missed"** — useful if your PC was off at 6 AM.

**Optional health check:** Repeat steps 2–9 to create a second task for `smsgate_health.py` at **5:50 AM**. This pings your SMS gateway before the texts go out and alerts you via Telegram if something's wrong. (Only relevant if using smsgate.)

---

### Mac — launchd (Recommended)

1. Open TextEdit. Go to **Format > Make Plain Text**.
2. Paste this in and fill in your paths:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.yourname.gm-text</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/python3</string>
    <string>/Users/YourName/good-morning-text/gm_text.py</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>6</integer>
    <key>Minute</key>
    <integer>0</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>/tmp/gm_text.log</string>
  <key>StandardErrorPath</key>
  <string>/tmp/gm_text.log</string>
</dict>
</plist>
```

3. Save it as `com.yourname.gm-text.plist` in `~/Library/LaunchAgents/`.
4. In Terminal, run:
   ```
   launchctl load ~/Library/LaunchAgents/com.yourname.gm-text.plist
   ```

**Note:** Your Mac needs to be awake at 6 AM. Go to **System Settings > Battery** and look for a Power Nap or scheduled wake option.

---

### Mac — cron (Simpler Alternative)

1. In Terminal, run: `crontab -e`
2. Add these lines (adjust paths):
   ```
   50 5 * * * /usr/bin/python3 /Users/YourName/good-morning-text/smsgate_health.py
   0  6 * * * /usr/bin/python3 /Users/YourName/good-morning-text/gm_text.py
   ```
3. Save and exit.

**Note:** macOS may ask you to grant Terminal Full Disk Access. If cron doesn't run, go to **System Settings > Privacy & Security > Full Disk Access** and add Terminal.

---

## Customize What Gets Sent

The inspirational quote is just the default. The script fetches it from [ZenQuotes](https://zenquotes.io) — a free API that returns a random quote every time. You can swap it out for any of these free alternatives, or skip the API entirely and write your own message.

### Free content APIs worth trying

| What it sends | API | Free? |
|---|---|---|
| Inspirational quotes | [zenquotes.io/api/random](https://zenquotes.io/api/random) | Yes (current default) |
| Quotes (larger database) | [api.quotable.io/random](https://api.quotable.io/random) | Yes |
| Random fun fact | [uselessfacts.jsyk.com/api/v1/facts/random](https://uselessfacts.jsyk.com/api/v1/facts/random) | Yes |
| Dad joke | [icanhazdadjoke.com](https://icanhazdadjoke.com) | Yes |
| Random trivia question | [opentdb.com/api.php?amount=1](https://opentdb.com/api.php?amount=1) | Yes |
| Daily affirmation | [affirmations.dev](https://www.affirmations.dev) | Yes |
| Word of the day | [wordnik.com/developers](https://developer.wordnik.com) | Free tier |
| Bible verse | [bible-api.com/john+3:16](https://bible-api.com) | Yes |

### How to change it

The `fetch_quote()` function in `gm_text.py` is where the content comes from. Ask Claude Code to swap it:

- "Change the daily content to a random fun fact instead of a quote"
- "Send a dad joke instead of an inspirational quote"
- "Use the Quotable API instead of ZenQuotes"
- "Skip the API — just send a fixed message every day"

Claude will rewrite just that function. Everything else stays the same.

---

## Troubleshooting

**"No module named requests"**
Run `pip install requests` (Windows) or `pip3 install requests` (Mac).

**"FileNotFoundError: config.env"**
Make sure `config.env` (not `config.env.template`) is in the same folder as `gm_text.py`.

**SMS gateway connection error (smsgate)**
Check that the SMS Gateway app is open on your phone with the foreground service enabled. Log in at [sms-gate.app](https://sms-gate.app) and send a test text from the browser to confirm your credentials work.

**Twilio error: "unverified number"**
On a free Twilio trial account, you can only send to numbers you've verified. Upgrade your account or verify each recipient's number at twilio.com/console.

**Script works manually but not at 6 AM**
Your PC was probably asleep. Enable "Wake the computer to run this task" in Task Scheduler (Windows) or Power Nap (Mac).

**macOS cron won't run**
Go to System Settings > Privacy & Security > Full Disk Access and add Terminal.

---

## Using Claude Code to Customize

This project includes a `CLAUDE.md` file. When you open the project in Claude Code, Claude already understands what everything does.

Open a terminal in the project folder and run `claude`. Then ask in plain English:

- "Add a new contact named Mike with number +15551234567"
- "I want to skip sending texts on Sundays"
- "Change the greeting from 'Good morning' to 'Rise and shine'"
- "The script failed — here's the error: [paste it]. What's wrong?"
- "Can you make it log to a file so I can see what happened each morning?"

Claude will read the actual code, make the change, and explain what it did.
