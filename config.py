"""
External configuration for WhatsApp group broadcast.
Override via environment variables or a .env file in this directory.
"""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

REQUIRED_GROUP_COUNT = 9


def _parse_group_ids(raw: str | None, fallback: list[str]) -> list[str]:
    if not raw:
        return fallback
    return [part.strip() for part in raw.split(",") if part.strip()]


def normalize_group_id(group_id: str) -> str:
    """Accept invite URLs, invite codes, or WhatsApp group JIDs (…@g.us)."""
    value = group_id.strip().lstrip("+")
    if "chat.whatsapp.com/" in value:
        value = value.rsplit("/", 1)[-1]
    value = value.split("?")[0].strip()
    return value


# Invite codes from https://chat.whatsapp.com/XXXX (use only the code, not the full URL).
# Comma-separated in WHATSAPP_GROUP_IDS, or edit the list below.
_DEFAULT_GROUP_IDS = [
    "I7igb4MiPFJ42gIv3PGxLi",
]

# How to send:
#   favorites   — Selenium: open each chat under WhatsApp Web → Favorites (recommended)
#   manual      — you open the chat, press Enter in terminal
#   search      — pyautogui search by GROUP_SEARCH_NAME
#   invite_chat / invite_web — invite link flows
SEND_METHOD: str = os.getenv("SEND_METHOD", "favorites").strip().lower()

# Max chats to message from Favorites (your groups pinned there).
FAVORITES_MAX_CHATS: int = int(os.getenv("FAVORITES_MAX_CHATS", "9"))

# Persistent Chrome profile so you stay logged in after scanning QR once.
CHROME_PROFILE_DIR: Path = Path(
    os.getenv(
        "CHROME_PROFILE_DIR",
        str(Path(__file__).resolve().parent / ".chrome_whatsapp_profile"),
    )
)

QR_LOGIN_TIMEOUT: int = int(os.getenv("QR_LOGIN_TIMEOUT", "180"))
SELENIUM_HEADLESS: bool = os.getenv("SELENIUM_HEADLESS", "false").lower() in (
    "1",
    "true",
    "yes",
)
SELENIUM_CLOSE_BROWSER: bool = os.getenv("SELENIUM_CLOSE_BROWSER", "true").lower() in (
    "1",
    "true",
    "yes",
)

# Exact name (or unique substring) of the group as shown in WhatsApp Web search. Used when SEND_METHOD=search.
GROUP_SEARCH_NAME: str = os.getenv("GROUP_SEARCH_NAME", "")

GROUP_IDS: list[str] = [
    normalize_group_id(gid)
    for gid in _parse_group_ids(os.getenv("WHATSAPP_GROUP_IDS"), _DEFAULT_GROUP_IDS)
]

_DEFAULT_MESSAGE = """\
📍 https://maps.app.goo.gl/wjY2avqovGUR9G6g9?g_st=ic

🚨 $670/month | Summer Housing Near Northeastern (Jun–Sept) 🚨
📍 The Longwood Apartments (1575 Tremont St, Boston)

🛏️ Shared room spot (All Boys Apartment)
❌ No move-in fee

━━━━━━━━━━━━━━

💰 RENT DETAILS

$670/month
⚡ Electricity + Wi-Fi: ~$20/person/month (shared)

✔️ Bed, desk, chair included
✔️ Heat, AC, hot water, gas included

━━━━━━━━━━━━━━

📍 LOCATION (BIG ADVANTAGE)

🚶 15 min walk to Northeastern University
🚇 2–5 min walk to Green Line (Brigham Circle)
🏥 Close to Longwood Medical Area
🛒 Walkable to groceries, cafés, pharmacies

━━━━━━━━━━━━━━

🏢 BUILDING FEATURES

💪 24/7 gym
🛎️ Concierge + secure entry
🛋️ Lounge + study spaces
📦 Package room
🛠️ 24/7 maintenance
🌇 Balcony + skyline views

━━━━━━━━━━━━━━

🎯 BEST FOR

✔️ Northeastern students
✔️ Summer interns
✔️ Co-op students
✔️ Medical interns

━━━━━━━━━━━━━━

⚠️ LIMITED SUMMER SPOTS AVAILABLE
First come, first served

📲 Contact: https://wa.me/15713095685
🎥 Tour: https://youtu.be/9AdrWJRKnwk?si=73DbYWLHf0u9A0cC\
"""

MESSAGE: str = os.getenv("WHATSAPP_MESSAGE", _DEFAULT_MESSAGE)

# Scheduler interval (minutes). Default: every 2 hours.
INTERVAL_MINUTES: int = int(os.getenv("INTERVAL_MINUTES", "120"))

# Seconds to wait after opening a chat before pasting the message.
CHAT_LOAD_SECONDS: int = int(os.getenv("CHAT_LOAD_SECONDS", os.getenv("WAIT_TIME", "12")))

# Max seconds to wait for the compose box after clicking a chat row.
COMPOSE_WAIT_SECONDS: int = int(os.getenv("COMPOSE_WAIT_SECONDS", "25"))

# Verbose Selenium step logs (row clicks, compose detection, timeouts).
SELENIUM_DEBUG: bool = os.getenv("SELENIUM_DEBUG", "true").lower() in (
    "1",
    "true",
    "yes",
)

# WhatsApp Web needs a wide viewport or #main (compose panel) stays out of the DOM.
SELENIUM_WINDOW_WIDTH: int = int(os.getenv("SELENIUM_WINDOW_WIDTH", "1400"))
SELENIUM_WINDOW_HEIGHT: int = int(os.getenv("SELENIUM_WINDOW_HEIGHT", "900"))

# Seconds to wait after clicking Send.
SEND_PAUSE_SECONDS: int = int(os.getenv("SEND_PAUSE_SECONDS", "2"))

# Scroll step (px) when scanning the Favourites list (virtualized — off-screen rows must be scrolled into view).
FAVOURITES_SCROLL_STEP_PX: int = int(os.getenv("FAVOURITES_SCROLL_STEP_PX", "400"))

# macOS/Windows: browser used for WhatsApp Web (macOS `open -a` name).
BROWSER_APP: str = os.getenv("BROWSER_APP", "Google Chrome")

# Open send?phone=&text= URL so the message is pre-filled (recommended).
USE_PREFILLED_URL: bool = os.getenv("USE_PREFILLED_URL", "true").lower() in (
    "1",
    "true",
    "yes",
)

# Paste full message via clipboard (fast). Set false to type character-by-character.
USE_CLIPBOARD_PASTE: bool = os.getenv("USE_CLIPBOARD_PASTE", "true").lower() in (
    "1",
    "true",
    "yes",
)

# Set true to skip the immediate send-all-groups test on startup.
SKIP_STARTUP_TEST: bool = os.getenv("SKIP_STARTUP_TEST", "false").lower() in (
    "1",
    "true",
    "yes",
)

# Legacy name used by pywhatkit invite-code path.
WAIT_TIME: int = CHAT_LOAD_SECONDS

# Close browser tab after each send (recommended on Windows for 9 sequential sends).
TAB_CLOSE: bool = os.getenv("TAB_CLOSE", "true").lower() in ("1", "true", "yes")
CLOSE_TIME: int = int(os.getenv("CLOSE_TIME", "3"))

# Random pause between groups (seconds) to reduce rate limiting.
DELAY_BETWEEN_GROUPS_MIN: float = float(os.getenv("DELAY_BETWEEN_GROUPS_MIN", "8"))
DELAY_BETWEEN_GROUPS_MAX: float = float(os.getenv("DELAY_BETWEEN_GROUPS_MAX", "12"))

# Seconds to wait before retrying a failed group send.
RETRY_DELAY_SECONDS: int = int(os.getenv("RETRY_DELAY_SECONDS", "10"))

# Logging
LOG_FILE: str = os.getenv("LOG_FILE", "whatsapp_sender.log")
LOG_MAX_BYTES: int = int(os.getenv("LOG_MAX_BYTES", str(5 * 1024 * 1024)))
LOG_BACKUP_COUNT: int = int(os.getenv("LOG_BACKUP_COUNT", "5"))

# Use instant send (recommended). Set false to use scheduled sendwhatmsg_to_group.
USE_INSTANT_SEND: bool = os.getenv("USE_INSTANT_SEND", "true").lower() in (
    "1",
    "true",
    "yes",
)

# Only used when USE_INSTANT_SEND is false (hour 0–23, minute 0–59).
SCHEDULED_HOUR: int = int(os.getenv("SCHEDULED_HOUR", "12"))
SCHEDULED_MINUTE: int = int(os.getenv("SCHEDULED_MINUTE", "0"))


def validate_config() -> None:
    if SEND_METHOD == "favorites":
        if FAVORITES_MAX_CHATS < 1:
            raise ValueError("FAVORITES_MAX_CHATS must be at least 1.")
        return
    if len(GROUP_IDS) != REQUIRED_GROUP_COUNT:
        raise ValueError(
            f"Exactly {REQUIRED_GROUP_COUNT} group IDs required; got {len(GROUP_IDS)}."
        )
    placeholders = {f"REPLACE_WITH_GROUP_ID_{i}" for i in range(1, 10)}
    unresolved = [gid for gid in GROUP_IDS if gid in placeholders or not gid]
    if unresolved:
        raise ValueError(
            "Replace placeholder group IDs in config.py or set WHATSAPP_GROUP_IDS."
        )
    if DELAY_BETWEEN_GROUPS_MIN > DELAY_BETWEEN_GROUPS_MAX:
        raise ValueError("DELAY_BETWEEN_GROUPS_MIN cannot exceed MAX.")
    if INTERVAL_MINUTES < 1:
        raise ValueError("INTERVAL_MINUTES must be at least 1.")
