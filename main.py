"""
WhatsApp group broadcast: send one message to groups on a fixed interval.
Requires Chrome, logged-in WhatsApp Web, and valid group IDs or invite codes.
"""

from __future__ import annotations

import logging
import os
import platform
import random
import subprocess
import sys
import time
from datetime import datetime
from logging.handlers import RotatingFileHandler
from urllib.parse import quote

import pyperclip
import pywhatkit
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger
from pyautogui import click, hotkey, press, typewrite
from pyautogui import size as screen_size
from pywhatkit.core import core as pw_core

import config

try:
    import pygetwindow as gw
except ImportError:
    gw = None  # type: ignore[assignment]


def _group_jid(group_id: str) -> str:
    gid = group_id.strip().lstrip("+")
    if "@g.us" not in gid:
        return f"{gid}@g.us"
    return gid


def _is_group_jid(group_id: str) -> bool:
    return "@g.us" in group_id


def _is_invite_code(group_id: str) -> bool:
    return not _is_group_jid(group_id) and not group_id.startswith("+")


def log_system(logger: logging.Logger, detail: str) -> None:
    logger.info(
        "%s | SYSTEM | %s",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        detail,
    )
    for handler in logger.handlers:
        handler.flush()


def _open_whatsapp_url(url: str) -> None:
    system = platform.system()
    if system == "Darwin":
        subprocess.run(["open", "-a", config.BROWSER_APP, url], check=False)
    elif system == "Windows":
        os.startfile(url)  # noqa: S606 — Windows default browser
    else:
        import webbrowser

        webbrowser.open(url)


def _focus_browser(logger: logging.Logger) -> None:
    log_system(logger, f"focusing {config.BROWSER_APP}")
    if platform.system() == "Darwin":
        subprocess.run(
            [
                "osascript",
                "-e",
                f'tell application "{config.BROWSER_APP}" to activate',
            ],
            check=False,
        )
    time.sleep(1.5)


def _click_compose_box(logger: logging.Logger) -> None:
    """Click WhatsApp's message input (bottom of browser window, not screen center)."""
    _focus_browser(logger)

    if gw is not None:
        titles = ("WhatsApp", "Chrome", "Google Chrome")
        candidates = [
            w
            for w in gw.getAllWindows()
            if w.title and any(t in w.title for t in titles)
        ]
        if candidates:
            win = candidates[0]
            try:
                if win.isMinimized:
                    win.restore()
                win.activate()
                time.sleep(0.8)
                x = win.left + win.width // 2
                y = win.top + win.height - 90
                log_system(logger, f"clicking compose box at ({x}, {y})")
                click(x, y)
                return
            except Exception as exc:
                log_system(logger, f"window click failed, using fallback ({exc})")

    width, height = screen_size()
    x, y = width / 2, height - 120
    log_system(logger, f"clicking compose box (fallback) at ({int(x)}, {int(y)})")
    click(x, y)


def _build_send_url(gid: str, message: str) -> str:
    """WhatsApp Web URL with message pre-filled in the compose box."""
    phone = quote(gid, safe="")
    return f"https://web.whatsapp.com/send?phone={phone}&text={quote(message)}"


def _paste_message(message: str) -> None:
    pyperclip.copy(message)
    time.sleep(0.5)
    if platform.system() == "Darwin":
        hotkey("command", "v")
    else:
        hotkey("ctrl", "v")
    time.sleep(0.8)


def _press_send() -> None:
    time.sleep(0.3)
    press("enter")
    time.sleep(config.SEND_PAUSE_SECONDS)
    press("enter")


def _send_via_prefilled_url(
    logger: logging.Logger,
    gid: str,
    message: str,
    load_seconds: int,
) -> None:
    url = _build_send_url(gid, message)
    log_system(logger, "opening WhatsApp with message pre-filled in compose box")
    _open_whatsapp_url(url)
    log_system(
        logger,
        f"waiting {load_seconds}s — confirm the message appears in Chrome, then it will send",
    )
    time.sleep(load_seconds)
    _focus_browser(logger)
    _click_compose_box(logger)
    time.sleep(0.5)
    log_system(logger, "pressing Enter to send")
    _press_send()


def _paste_and_send_in_open_chat(logger: logging.Logger, message: str) -> None:
    _focus_browser(logger)
    _click_compose_box(logger)
    time.sleep(0.5)
    log_system(logger, f"pasting message ({len(message)} characters)")
    _paste_message(message)
    log_system(logger, "pressing Enter to send")
    _press_send()


def _send_via_manual(logger: logging.Logger, message: str) -> None:
    """User opens the group chat manually; script only pastes and sends."""
    log_system(logger, "opening WhatsApp Web")
    _open_whatsapp_url("https://web.whatsapp.com")
    time.sleep(5)
    print(
        "\n"
        "══════════════════════════════════════════════════════════\n"
        "  1. In Chrome: open the GROUP CHAT (left sidebar)\n"
        "  2. Click the message box at the bottom\n"
        "  3. Come back here and press ENTER to paste and send\n"
        "══════════════════════════════════════════════════════════\n",
        flush=True,
    )
    input()
    _paste_and_send_in_open_chat(logger, message)


def _send_via_search(logger: logging.Logger, search_name: str, message: str) -> None:
    if not search_name.strip():
        raise ValueError("Set GROUP_SEARCH_NAME in config for SEND_METHOD=search")

    log_system(logger, "opening WhatsApp Web")
    _open_whatsapp_url("https://web.whatsapp.com")
    log_system(logger, f"waiting {config.CHAT_LOAD_SECONDS}s for chats to load")
    time.sleep(config.CHAT_LOAD_SECONDS)
    _focus_browser(logger)

    # Click search box (top-left of WhatsApp Web in Chrome).
    if gw is not None:
        candidates = [
            w
            for w in gw.getAllWindows()
            if w.title and ("WhatsApp" in w.title or "Chrome" in w.title)
        ]
        if candidates:
            win = candidates[0]
            win.activate()
            time.sleep(0.5)
            click(win.left + 220, win.top + 80)
        else:
            width, _ = screen_size()
            click(width * 0.15, 120)
    else:
        width, _ = screen_size()
        click(width * 0.15, 120)

    time.sleep(0.5)
    log_system(logger, f"searching for group: {search_name}")
    if platform.system() == "Darwin":
        hotkey("command", "a")
    else:
        hotkey("ctrl", "a")
    time.sleep(0.2)
    typewrite(search_name, interval=0.03)
    time.sleep(2)
    press("enter")
    time.sleep(2)
    _paste_and_send_in_open_chat(logger, message)


def _send_via_invite_chat(
    logger: logging.Logger,
    invite_code: str,
    message: str,
    load_seconds: int,
) -> None:
    url = f"https://chat.whatsapp.com/{invite_code}"
    log_system(logger, f"opening {url}")
    _open_whatsapp_url(url)
    log_system(logger, f"waiting {load_seconds}s — use WhatsApp Web if a browser prompt appears")
    time.sleep(load_seconds)
    _paste_and_send_in_open_chat(logger, message)


def _send_via_invite_web(
    logger: logging.Logger,
    invite_code: str,
    message: str,
    load_seconds: int,
) -> None:
    url = f"https://web.whatsapp.com/accept?code={invite_code}"
    log_system(logger, f"opening invite link for group {invite_code}")
    _open_whatsapp_url(url)
    log_system(
        logger,
        f"waiting {load_seconds}s — join/open the group in Chrome if prompted",
    )
    time.sleep(load_seconds)
    _paste_and_send_in_open_chat(logger, message)


def _send_via_invite_code(
    logger: logging.Logger,
    invite_code: str,
    message: str,
    load_seconds: int,
) -> None:
    method = config.SEND_METHOD
    if method == "manual":
        _send_via_manual(logger, message)
    elif method == "search":
        _send_via_search(logger, config.GROUP_SEARCH_NAME, message)
    elif method == "invite_chat":
        _send_via_invite_chat(logger, invite_code, message, load_seconds)
    elif method == "invite_web":
        _send_via_invite_web(logger, invite_code, message, load_seconds)
    else:
        raise ValueError(
            f"Unknown SEND_METHOD={method!r}. Use manual, search, invite_chat, or invite_web."
        )


def _send_via_chat_paste(
    logger: logging.Logger,
    gid: str,
    message: str,
    load_seconds: int,
) -> None:
    url = f"https://web.whatsapp.com/chat/{gid}"
    log_system(logger, f"opening chat URL for {gid}")
    _open_whatsapp_url(url)
    log_system(logger, f"waiting {load_seconds}s for chat to load")
    time.sleep(load_seconds)
    _click_compose_box(logger)
    time.sleep(0.5)
    log_system(logger, f"pasting message ({len(message)} characters)")
    _paste_message(message)
    log_system(logger, "pressing Enter to send")
    _press_send()


def _send_group_jid_instantly(
    logger: logging.Logger,
    group_id: str,
    message: str,
    *,
    load_seconds: int,
    tab_close: bool,
    close_time: int,
) -> None:
    gid = _group_jid(group_id)
    log_system(
        logger,
        "IMPORTANT: watch Chrome — if chat does not open, use invite link codes in config",
    )

    if config.USE_PREFILLED_URL:
        _send_via_prefilled_url(logger, gid, message, load_seconds)
    else:
        _send_via_chat_paste(logger, gid, message, load_seconds)

    if tab_close:
        log_system(logger, f"closing tab in {close_time}s")
        _focus_browser(logger)
        pw_core.close_tab(wait_time=close_time)


def setup_logging() -> logging.Logger:
    logger = logging.getLogger("whatsapp_sender")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter("%(message)s")

    file_handler = RotatingFileHandler(
        config.LOG_FILE,
        maxBytes=config.LOG_MAX_BYTES,
        backupCount=config.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger


def log_event(
    logger: logging.Logger,
    group_id: str,
    status: str,
    error: str | None = None,
) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if error:
        logger.info("%s | %s | %s | %s", ts, group_id, status, error)
    else:
        logger.info("%s | %s | %s", ts, group_id, status)


def _dispatch_message(
    logger: logging.Logger,
    group_id: str,
    message: str,
) -> None:
    kwargs = {
        "tab_close": config.TAB_CLOSE,
        "close_time": config.CLOSE_TIME,
    }
    if _is_group_jid(group_id):
        if not config.USE_INSTANT_SEND:
            raise ValueError("Scheduled send is not supported for @g.us JIDs.")
        _send_group_jid_instantly(
            logger,
            group_id,
            message,
            load_seconds=config.CHAT_LOAD_SECONDS,
            **kwargs,
        )
        return
    if _is_invite_code(group_id):
        _send_via_invite_code(logger, group_id, message, config.CHAT_LOAD_SECONDS)
        if kwargs.get("tab_close"):
            log_system(logger, f"closing tab in {kwargs['close_time']}s")
            _focus_browser(logger)
            pw_core.close_tab(wait_time=kwargs["close_time"])
        return
    pywhatkit_kwargs = {"wait_time": config.WAIT_TIME, **kwargs}
    if config.USE_INSTANT_SEND:
        pywhatkit.sendwhatmsg_to_group_instantly(group_id, message, **pywhatkit_kwargs)
    else:
        pywhatkit.sendwhatmsg_to_group(
            group_id,
            message,
            config.SCHEDULED_HOUR,
            config.SCHEDULED_MINUTE,
            **pywhatkit_kwargs,
        )


def send_to_group(
    logger: logging.Logger,
    group_id: str,
    message: str,
    *,
    run_label: str = "",
) -> bool:
    prefix = f"{run_label} " if run_label else ""
    status_base = prefix.strip()

    for attempt in (1, 2):
        try:
            _dispatch_message(logger, group_id, message)
            log_event(
                logger,
                group_id,
                f"{status_base} sent (verify in WhatsApp)".strip(),
            )
            return True
        except Exception as exc:
            err = f"{type(exc).__name__}: {exc}"
            if attempt == 1:
                log_event(logger, group_id, f"{status_base} retry".strip(), err)
                time.sleep(config.RETRY_DELAY_SECONDS)
            else:
                log_event(logger, group_id, f"{status_base} failed".strip(), err)

    return False


def _between_group_delay() -> None:
    delay = random.uniform(
        config.DELAY_BETWEEN_GROUPS_MIN,
        config.DELAY_BETWEEN_GROUPS_MAX,
    )
    time.sleep(delay)


def send_to_all_groups(logger: logging.Logger, *, run_label: str = "") -> dict[str, int]:
    if config.SEND_METHOD == "favorites":
        from selenium_favorites import send_to_favorites

        result = send_to_favorites(
            logger,
            config.MESSAGE,
            run_label=run_label,
            log_system=log_system,
            log_event=log_event,
        )
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        summary = (
            f"{ts} | SUMMARY | {run_label}complete "
            f"sent={result['sent']} failed={result['failed']}"
        ).strip()
        logger.info(summary)
        return result

    sent = 0
    failed = 0

    total = len(config.GROUP_IDS)
    for index, group_id in enumerate(config.GROUP_IDS):
        log_system(logger, f"group {index + 1}/{total} starting — {group_id}")
        if send_to_group(logger, group_id, config.MESSAGE, run_label=run_label):
            sent += 1
        else:
            failed += 1

        if index < len(config.GROUP_IDS) - 1:
            _between_group_delay()

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    summary = f"{ts} | SUMMARY | {run_label}complete sent={sent} failed={failed}".strip()
    logger.info(summary)
    return {"sent": sent, "failed": failed}


def run_startup_test(logger: logging.Logger) -> None:
    if config.SEND_METHOD == "favorites":
        log_system(
            logger,
            f"startup_test | favorites (max {config.FAVORITES_MAX_CHATS} chats, Ctrl+C to abort)",
        )
    else:
        log_system(
            logger,
            f"startup_test | sending to {config.REQUIRED_GROUP_COUNT} groups (Ctrl+C to abort)",
        )
    result = send_to_all_groups(logger, run_label="TEST")
    if result["failed"] > 0:
        logger.info(
            "%s | SYSTEM | startup_test | completed with %s failure(s)",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            result["failed"],
        )


def scheduled_broadcast(logger: logging.Logger) -> None:
    send_to_all_groups(logger)


def run_scheduler(logger: logging.Logger) -> None:
    scheduler = BlockingScheduler()
    scheduler.add_job(
        scheduled_broadcast,
        trigger=IntervalTrigger(minutes=config.INTERVAL_MINUTES),
        args=[logger],
        id="whatsapp_group_broadcast",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    logger.info(
        "%s | SYSTEM | scheduler | every %s minutes",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        config.INTERVAL_MINUTES,
    )
    scheduler.start()


def main() -> int:
    try:
        config.validate_config()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    logger = setup_logging()
    if config.SEND_METHOD != "favorites":
        log_system(
            logger,
            "macOS: grant Accessibility to Terminal/Cursor (System Settings → Privacy)",
        )
    if config.SEND_METHOD == "favorites":
        log_system(
            logger,
            f"started | mode=favorites max_chats={config.FAVORITES_MAX_CHATS} "
            f"interval={config.INTERVAL_MINUTES}m",
        )
    else:
        logger.info(
            "%s | SYSTEM | started | groups=%s interval=%sm",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            len(config.GROUP_IDS),
            config.INTERVAL_MINUTES,
        )

    if config.SKIP_STARTUP_TEST:
        log_system(logger, "startup_test skipped (SKIP_STARTUP_TEST=true)")
    else:
        try:
            run_startup_test(logger)
        except KeyboardInterrupt:
            logger.info(
                "%s | SYSTEM | aborted | startup test interrupted",
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            )
            return 130

    try:
        run_scheduler(logger)
    except (KeyboardInterrupt, SystemExit):
        logger.info(
            "%s | SYSTEM | stopped",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )
        return 0


if __name__ == "__main__":
    sys.exit(main())
