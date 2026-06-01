# WhatsApp Group Broadcast Automation

Automate sending the same message to multiple WhatsApp **group chats** on a fixed schedule (default: every 2 hours). Built for **macOS and Windows**, Python 3.10+.

The recommended mode uses **WhatsApp Web** + **Selenium** to message every chat under your **Favourites** filter—no group invite codes or `@g.us` IDs required.

---

## Features

- **Favourites mode (default)** — Opens each pinned chat in WhatsApp Web, pastes your listing, and taps Send.
- **Scheduled broadcasts** — APScheduler runs a full pass immediately on startup (test), then every `INTERVAL_MINUTES`.
- **Persistent Chrome login** — Scan QR once; session stored in `.chrome_whatsapp_profile/`.
- **Retries** — One automatic retry per chat on failure.
- **Rotating logs** — `whatsapp_sender.log` with per-chat status and DEBUG traces.
- **Legacy modes** — Invite-link / pywhatkit / manual search (see [Send methods](#send-methods)).

---

## How it works (Favourites mode)

```mermaid
flowchart LR
  A[main.py] --> B[Chrome + WhatsApp Web]
  B --> C[Click Favourites tab]
  C --> D[Scan list-item-0..N in #pane-side]
  D --> E[For each chat]
  E --> F[Pointer-click row]
  F --> G[Paste message via clipboard]
  G --> H[Click Send]
  H --> E
```

1. Launches Chrome with a dedicated profile and opens [web.whatsapp.com](https://web.whatsapp.com).
2. Clicks the **Favourites** filter so only starred/pinned chats appear.
3. Scrolls the virtualized chat list (`#pane-side`) and records each row as `(list-item index, title)`.
4. For each chat: focuses the list, **real mouse-clicks** the row (ActionChains / CDP), waits for the compose box, pastes `MESSAGE`, sends.
5. Waits a random 8–12s between chats, then repeats on the scheduler interval.

**Important:** WhatsApp Web must be **wide enough** (~1100px+) so the right panel (`#main`) and compose box exist in the DOM. Narrow windows show only the chat list and clicks will not open conversations.

---

## Requirements

| Requirement | Notes |
|-------------|--------|
| **Python** | 3.10 or newer |
| **Google Chrome** | Installed; used by Selenium |
| **WhatsApp account** | Logged into WhatsApp Web |
| **Pinned groups** | All target groups under **Favourites** in WhatsApp Web |
| **macOS** | For non-Selenium modes: Accessibility permission for Terminal/Cursor |

---

## Quick start

### 1. Clone or open the project

```bash
cd "/path/to/whatsapp automation"
```

### 2. Create a virtual environment and install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Pin your groups in WhatsApp Web

On [web.whatsapp.com](https://web.whatsapp.com):

1. Star or pin every group you want to message so they appear under **Favourites**.
2. Confirm the Favourites list shows all targets (up to `FAVORITES_MAX_CHATS`, default 9).

### 4. Configure your message

Edit the message in `config.py` (`_DEFAULT_MESSAGE` / `MESSAGE`) or set `WHATSAPP_MESSAGE` in `.env` (see [Configuration](#configuration)).

### 5. Run

```bash
python main.py
```

- First run: Chrome opens → scan **QR code** if prompted → startup **TEST** sends to all Favourites chats → scheduler runs every 2 hours.
- Stop with `Ctrl+C`.

Keep Chrome **open and maximized** during a run. Do not close the automated browser window mid-pass.

---

## Configuration

Settings live in **`config.py`** and can be overridden with a **`.env`** file in the project root (`python-dotenv` loads it automatically).

### Essential settings

| Variable | Default | Description |
|----------|---------|-------------|
| `SEND_METHOD` | `favorites` | Use `favorites` for Selenium (recommended). |
| `FAVORITES_MAX_CHATS` | `9` | Max chats to scan and message from Favourites. |
| `INTERVAL_MINUTES` | `120` | Minutes between full broadcast cycles. |
| `WHATSAPP_MESSAGE` | (in `config.py`) | Full message text to send. |
| `CHROME_PROFILE_DIR` | `.chrome_whatsapp_profile/` | Chrome user data (keeps you logged in). |

### Selenium / timing

| Variable | Default | Description |
|----------|---------|-------------|
| `SELENIUM_WINDOW_WIDTH` | `1400` | Browser width; keep ≥ 1100 for side-by-side layout. |
| `SELENIUM_WINDOW_HEIGHT` | `900` | Browser height. |
| `SELENIUM_HEADLESS` | `false` | Headless not recommended (QR + layout). |
| `SELENIUM_CLOSE_BROWSER` | `true` | Close Chrome when the script exits. |
| `SELENIUM_DEBUG` | `true` | Verbose `DEBUG \| …` lines in the log. |
| `QR_LOGIN_TIMEOUT` | `180` | Seconds to wait for login / chat list. |
| `COMPOSE_WAIT_SECONDS` | `25` | Max wait for compose box after opening a chat. |
| `CHAT_LOAD_SECONDS` | `12` | Pause after chat opens before pasting. |
| `SEND_PAUSE_SECONDS` | `2` | Pause after clicking Send. |
| `DELAY_BETWEEN_GROUPS_MIN` | `8` | Min seconds between chats. |
| `DELAY_BETWEEN_GROUPS_MAX` | `12` | Max seconds between chats. |
| `RETRY_DELAY_SECONDS` | `10` | Pause before retrying a failed chat. |
| `FAVOURITES_SCROLL_STEP_PX` | `400` | Scroll step when scanning virtual list. |
| `SKIP_STARTUP_TEST` | `false` | Set `true` to skip the immediate TEST run. |

### Example `.env`

```env
SEND_METHOD=favorites
FAVORITES_MAX_CHATS=9
INTERVAL_MINUTES=120
SELENIUM_DEBUG=false
SELENIUM_WINDOW_WIDTH=1400
SELENIUM_WINDOW_HEIGHT=900
SKIP_STARTUP_TEST=false
```

---

## Send methods

Set `SEND_METHOD` in `.env` or `config.py`.

| Method | Description | When to use |
|--------|-------------|-------------|
| **`favorites`** | Selenium + WhatsApp Web Favourites list | **Recommended** — groups pinned in Web |
| `manual` | You open each chat; script pastes on Enter | Debugging / single group |
| `search` | PyAutoGUI searches by `GROUP_SEARCH_NAME` | One group by name |
| `invite_chat` / `invite_web` | pywhatkit + invite codes in `GROUP_IDS` | Legacy; often unreliable for groups |

For `favorites`, you do **not** need `WHATSAPP_GROUP_IDS`. For legacy modes, set nine invite codes:

```env
WHATSAPP_GROUP_IDS=code1,code2,code3,...
```

---

## Project structure

```
whatsapp automation/
├── main.py                 # Entry point, scheduler, legacy send modes
├── config.py               # Message, intervals, env-backed settings
├── selenium_favorites.py   # Favourites automation (Chrome / Selenium)
├── wa_selectors.py         # WhatsApp Web CSS selectors (from your DOM)
├── requirements.txt
├── whatsapp_sender.log     # Rotating log (created at runtime)
├── .chrome_whatsapp_profile/  # Chrome profile (login session; gitignore)
├── .env                    # Optional secrets / overrides (create yourself)
└── README.md
```

### `wa_selectors.py`

Selectors are taken from **your** WhatsApp Web DOM (not guessed). If WhatsApp updates their UI, re-inspect elements and update:

- **Favourites tab** — `FAVOURITES_FILTER`
- **Chat rows** — `#pane-side div[role="row"][data-testid^="list-item-"]`
- **Compose** — `div[data-testid="conversation-compose-box-input"]`
- **Send** — `button[aria-label="Send"][data-tab="11"]`

---

## Logging

Log file: **`whatsapp_sender.log`** (5 MB × 5 backups by default).

Example lines:

```
2026-06-01 00:29:06 | SYSTEM | found 9 favourite chat(s): NEU Summer 26' [#0], ...
2026-06-01 00:29:06 | SYSTEM | opening list-item-0 (NEU Summer 26')
2026-06-01 00:30:15 | NEU Summer 26' | TEST sent
2026-06-01 00:45:00 | SUMMARY | complete sent=9 failed=0
```

With `SELENIUM_DEBUG=true`, lines prefixed with `DEBUG |` show row clicks, viewport size, `#main` / compose detection, and timeout diagnostics.

---

## Troubleshooting

### Chat row clicks but nothing opens (`#main: missing`)

- **Widen Chrome** — Maximize the window; viewport should be at least ~1100px wide.
- Check log for `browser viewport WIDTHxHEIGHT` and warnings if width &lt; 1024.
- Ensure focus is on the list (script calls `focus_chat_list` after Favourites).

### `TimeoutException` on compose box

- Confirm you can **manually** open the same chat and see “Type a message”.
- Increase `COMPOSE_WAIT_SECONDS`.
- Run with `SELENIUM_DEBUG=true` and check whether `main=True compose=True` appears after `ActionChains click`.

### Wrong or duplicate chat names in scan

- The list is **virtualized**; the script scrolls per `list-item-N` index to read titles.
- Increase `FAVORITES_MAX_CHATS` if you have more pinned chats than the default.

### QR / login loop

- Delete `.chrome_whatsapp_profile/` and scan QR again (you will need to log in once more).
- Increase `QR_LOGIN_TIMEOUT`.

### `python` not found (macOS)

Use `python3` and the venv:

```bash
source .venv/bin/activate
python main.py
```

### Chrome / Chromedriver

`webdriver-manager` downloads a matching Chromedriver on first run. Keep Chrome updated.

### Legacy pyautogui modes on macOS

Grant **Accessibility** to Terminal or Cursor:  
**System Settings → Privacy & Security → Accessibility**.

---

## Operations tips

1. **First successful run** — Leave `SELENIUM_DEBUG=false` in `.env` for quieter logs.
2. **Long-running** — Run in `tmux`, `screen`, or as a background service; avoid sleep while laptop is closed if Chrome is throttled.
3. **Rate limits** — WhatsApp may restrict accounts that send repetitive bulk messages; adjust `INTERVAL_MINUTES` and delays; use at your own risk.
4. **Verify sends** — Logs say `sent (verify in WhatsApp)`; spot-check groups after the first TEST run.
5. **Do not commit** — `.env`, `.chrome_whatsapp_profile/`, and logs contain sensitive data.

---

## Legal and acceptable use

- Automating WhatsApp may violate [WhatsApp's Terms of Service](https://www.whatsapp.com/legal/terms-of-service).
- Only message groups where you have permission to post; avoid spam.
- This project is for personal/educational use; authors are not responsible for account bans or misuse.

---

## Dependencies

| Package | Purpose |
|---------|---------|
| `selenium` | Browser automation (Favourites mode) |
| `webdriver-manager` | Chromedriver management |
| `APScheduler` | Interval scheduling |
| `pyperclip` | Paste message into compose box |
| `python-dotenv` | Load `.env` |
| `pywhatkit` | Legacy invite / URL send modes |
| `PyGetWindow` | Window focus for legacy modes |

See `requirements.txt` for pinned versions.

---

## License

No license file is included. Treat as private tooling unless you add your own license.
