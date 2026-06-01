"""Send WhatsApp messages to every chat under Favorites via Selenium + DOM."""

from __future__ import annotations

import logging
import random
import time
from typing import TYPE_CHECKING

import pyperclip
from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver import Keys
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

import config
import wa_selectors as sel

if TYPE_CHECKING:
    from main import log_event, log_system


def _debug(logger: logging.Logger, log_system, message: str) -> None:
    if config.SELENIUM_DEBUG:
        log_system(logger, f"DEBUG | {message}")


def _element_rect_summary(el: WebElement) -> str:
    try:
        rect = el.rect
        return (
            f"tag={el.tag_name} displayed={el.is_displayed()} "
            f"rect=({rect['x']:.0f},{rect['y']:.0f},{rect['width']:.0f}x{rect['height']:.0f})"
        )
    except (StaleElementReferenceException, WebDriverException) as exc:
        return f"stale/unreadable ({type(exc).__name__})"


def _compose_debug_lines(driver: webdriver.Chrome) -> list[str]:
    lines: list[str] = []
    if not sel.COMPOSE_BOX:
        return ["compose selectors not configured"]
    for by, value in sel.COMPOSE_BOX:
        try:
            el = driver.find_element(by, value)
            label = el.get_attribute("aria-label") or ""
            lines.append(
                f"  {value!r}: found displayed={el.is_displayed()} "
                f"aria-label={label[:60]!r} {_element_rect_summary(el)}"
            )
        except NoSuchElementException:
            lines.append(f"  {value!r}: not in DOM")
    return lines


def _row_debug_lines(row: WebElement) -> list[str]:
    lines = [
        f"  data-testid={row.get_attribute('data-testid')!r}",
        f"  aria-selected={row.get_attribute('aria-selected')!r}",
        f"  {_element_rect_summary(row)}",
    ]
    title = _title_from_row(row)
    lines.append(f"  title from row={title!r}")
    return lines


def _page_debug_snapshot(
    driver: webdriver.Chrome, scroll_el: WebElement | None = None
) -> list[str]:
    lines: list[str] = []
    try:
        lines.append(f"  url={driver.current_url[:80]!r}")
    except WebDriverException:
        lines.append("  url=unavailable")
    try:
        rows = _find_chat_rows(driver)
        lines.append(f"  visible chat rows in DOM={len(rows)}")
    except WebDriverException as exc:
        lines.append(f"  chat rows: error {exc}")
    if scroll_el is not None:
        try:
            metrics = driver.execute_script(
                "return [arguments[0].scrollTop, arguments[0].scrollHeight, "
                "arguments[0].clientHeight, arguments[0].tagName, arguments[0].id];",
                scroll_el,
            )
            lines.append(
                f"  scrollEl tag={metrics[3]} id={metrics[4]!r} "
                f"top={metrics[0]} height={metrics[1]} client={metrics[2]}"
            )
        except WebDriverException as exc:
            lines.append(f"  scroll metrics: error {exc}")
    for by, value in sel.CONVERSATION_MAIN:
        try:
            main = driver.find_element(by, value)
            lines.append(f"  {value!r}: displayed={main.is_displayed()}")
        except NoSuchElementException:
            lines.append(f"  {value!r}: missing")
    lines.append(f"  compose_present={_compose_present(driver)}")
    lines.extend(_compose_debug_lines(driver))
    try:
        active = driver.switch_to.active_element
        lines.append(
            f"  activeElement tag={active.tag_name} "
            f"testid={active.get_attribute('data-testid')!r}"
        )
    except WebDriverException:
        lines.append("  activeElement: unavailable")
    return lines


def _wait_clickable(driver: webdriver.Chrome, timeout: int, *selectors: tuple[str, str]):
    last_error: Exception | None = None
    for by, value in selectors:
        try:
            return WebDriverWait(driver, timeout).until(
                EC.element_to_be_clickable((by, value))
            )
        except TimeoutException as exc:
            last_error = exc
    raise TimeoutException(f"No matching element for selectors: {selectors}") from last_error


def _wait_present(driver: webdriver.Chrome, timeout: int, *selectors: tuple[str, str]):
    last_error: Exception | None = None
    for by, value in selectors:
        try:
            return WebDriverWait(driver, timeout).until(
                EC.presence_of_element_located((by, value))
            )
        except TimeoutException as exc:
            last_error = exc
    raise TimeoutException(f"No matching element for selectors: {selectors}") from last_error


def create_driver() -> webdriver.Chrome:
    options = webdriver.ChromeOptions()
    profile_dir = str(config.CHROME_PROFILE_DIR.resolve())
    options.add_argument(f"--user-data-dir={profile_dir}")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
    options.add_experimental_option("useAutomationExtension", False)
    if config.SELENIUM_HEADLESS:
        options.add_argument("--headless=new")
        options.add_argument(f"--window-size={config.SELENIUM_WINDOW_WIDTH},{config.SELENIUM_WINDOW_HEIGHT}")
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)


def prepare_browser_window(
    driver: webdriver.Chrome,
    logger: logging.Logger,
    log_system,
) -> None:
    """Wide viewport so WhatsApp mounts #main + compose (narrow = list-only DOM)."""
    try:
        driver.maximize_window()
    except WebDriverException:
        pass
    driver.set_window_size(config.SELENIUM_WINDOW_WIDTH, config.SELENIUM_WINDOW_HEIGHT)
    time.sleep(0.5)
    width, height = driver.execute_script(
        "return [window.innerWidth, window.innerHeight];"
    )
    log_system(
        logger,
        f"browser viewport {width}x{height} "
        f"(target {config.SELENIUM_WINDOW_WIDTH}x{config.SELENIUM_WINDOW_HEIGHT})",
    )
    if width < 1024:
        log_system(
            logger,
            "warning: viewport < 1024px — WhatsApp may hide the chat panel (#main). "
            "Maximize Chrome manually if sends fail.",
        )
    _debug(logger, log_system, f"#main in DOM before any chat open: {_main_panel_present(driver)}")


def wait_for_whatsapp_ready(
    driver: webdriver.Chrome,
    logger: logging.Logger,
    log_system,
) -> None:
    log_system(
        logger,
        f"waiting up to {config.QR_LOGIN_TIMEOUT}s for WhatsApp Web (scan QR if shown)",
    )
    if not sel.CHAT_LIST_READY:
        raise RuntimeError("CHAT_LIST_READY selectors missing — provide DOM item 7.")
    _wait_present(driver, config.QR_LOGIN_TIMEOUT, *sel.CHAT_LIST_READY)
    time.sleep(1)
    log_system(logger, "WhatsApp Web is ready")


def _chat_list_scroll_element(driver: webdriver.Chrome) -> WebElement:
    """Return the element inside #pane-side that actually scrolls (not always the pane root)."""
    pane = _wait_present(driver, 10, *sel.CHAT_LIST_SCROLL)
    scroll_el = driver.execute_script(
        """
        const root = arguments[0];
        const nodes = [root, ...root.querySelectorAll('*')];
        for (const el of nodes) {
            if (el.scrollHeight > el.clientHeight + 5) return el;
        }
        return root;
        """,
        pane,
    )
    return scroll_el


def _chat_list_grid(driver: webdriver.Chrome) -> WebElement | None:
    for by, value in sel.CHAT_LIST_GRID:
        try:
            return driver.find_element(by, value)
        except NoSuchElementException:
            continue
    return None


def _row_list_index(row: WebElement) -> int:
    testid = row.get_attribute("data-testid") or ""
    if "list-item-" in testid:
        return int(testid.rsplit("list-item-", 1)[-1])
    return 10_000


def _normalize_title(title: str) -> str:
    return " ".join(title.split()).strip()


def click_favourites_filter(driver: webdriver.Chrome, logger: logging.Logger, log_system) -> None:
    if not sel.FAVOURITES_FILTER:
        raise RuntimeError("FAVOURITES_FILTER selectors missing.")
    tab = _wait_clickable(driver, 15, *sel.FAVOURITES_FILTER)
    if tab.get_attribute("aria-pressed") == "true":
        log_system(logger, "Favourites filter already active")
        return
    log_system(logger, "clicking Favourites filter tab")
    _safe_click(driver, tab)
    time.sleep(1)
    log_system(logger, f"Favourites tab aria-pressed={tab.get_attribute('aria-pressed')!r}")
    focus_chat_list(driver, logger, log_system)


def _find_chat_rows(driver: webdriver.Chrome) -> list[WebElement]:
    if not sel.CHAT_ROW:
        raise RuntimeError("CHAT_ROW selectors missing — provide DOM item 2.")
    for by, value in sel.CHAT_ROW:
        rows = driver.find_elements(by, value)
        if rows:
            return sorted(rows, key=_row_list_index)
    return []


def _title_from_row(row: WebElement) -> str | None:
    for css in sel.CHAT_TITLE_IN_ROW:
        try:
            el = row.find_element(By.CSS_SELECTOR, css)
            title = _normalize_title(el.get_attribute("title") or "")
            if title:
                return title
        except NoSuchElementException:
            continue
    return None


def _primary_row_target(row: WebElement) -> WebElement:
    for css in sel.CHAT_ROW_OPEN_TARGETS:
        try:
            return row.find_element(By.CSS_SELECTOR, css)
        except NoSuchElementException:
            continue
    return row


def _main_panel_present(driver: webdriver.Chrome) -> bool:
    if not sel.CONVERSATION_MAIN:
        return False
    for by, value in sel.CONVERSATION_MAIN:
        try:
            return driver.find_element(by, value).is_displayed()
        except NoSuchElementException:
            continue
    return False


def _compose_present(driver: webdriver.Chrome) -> bool:
    if not sel.COMPOSE_BOX:
        return False
    for by, value in sel.COMPOSE_BOX:
        try:
            el = driver.find_element(by, value)
            if el.is_displayed():
                return True
        except NoSuchElementException:
            continue
    return False


def _conversation_open(driver: webdriver.Chrome) -> bool:
    return _compose_present(driver) or _main_panel_present(driver)


def focus_chat_list(
    driver: webdriver.Chrome,
    logger: logging.Logger,
    log_system,
) -> None:
    """Move focus off filter tabs onto the chat list (activeElement was stuck on button)."""
    try:
        grid = _chat_list_grid(driver)
        target = grid if grid is not None else driver.find_element(By.ID, "pane-side")
        ActionChains(driver).move_to_element(target).click().perform()
        time.sleep(0.35)
        active = driver.switch_to.active_element
        _debug(
            logger,
            log_system,
            f"focus_chat_list | activeElement={active.tag_name} "
            f"testid={active.get_attribute('data-testid')!r}",
        )
    except (NoSuchElementException, WebDriverException) as exc:
        _debug(logger, log_system, f"focus_chat_list failed: {type(exc).__name__}: {exc}")


def _pointer_click(driver: webdriver.Chrome, element: WebElement) -> None:
    """Real mouse click (WhatsApp often ignores untrusted JS .click())."""
    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center', inline: 'nearest'});",
        element,
    )
    time.sleep(0.2)
    ActionChains(driver).move_to_element(element).pause(0.15).click().perform()


def _cdp_click(driver: webdriver.Chrome, element: WebElement) -> None:
    """Chrome DevTools trusted mouse events at element center."""
    point = driver.execute_script(
        """
        const r = arguments[0].getBoundingClientRect();
        return {x: r.left + r.width / 2, y: r.top + r.height / 2};
        """,
        element,
    )
    for event_type in ("mousePressed", "mouseReleased"):
        driver.execute_cdp_cmd(
            "Input.dispatchMouseEvent",
            {
                "type": event_type,
                "x": point["x"],
                "y": point["y"],
                "button": "left",
                "clickCount": 1,
            },
        )


def _wait_chat_open(
    driver: webdriver.Chrome,
    timeout: int,
    logger: logging.Logger,
    log_system,
    *,
    context: str,
    scroll_el: WebElement | None = None,
) -> None:
    """Poll until the message compose box is visible; log state on timeout."""
    _debug(logger, log_system, f"{context} | waiting up to {timeout}s for compose box")
    deadline = time.time() + timeout
    last_log = 0.0
    while time.time() < deadline:
        if _compose_present(driver):
            _debug(logger, log_system, f"{context} | compose box visible")
            return
        if _main_panel_present(driver):
            _debug(logger, log_system, f"{context} | #main visible, waiting for compose…")
        now = time.time()
        if now - last_log >= 5:
            remaining = int(deadline - now)
            _debug(
                logger,
                log_system,
                f"{context} | still waiting ({remaining}s left), compose not visible",
            )
            for line in _compose_debug_lines(driver):
                _debug(logger, log_system, line)
            last_log = now
        time.sleep(0.4)

    _debug(logger, log_system, f"{context} | TIMEOUT — compose never appeared")
    for line in _page_debug_snapshot(driver, scroll_el):
        _debug(logger, log_system, line)
    raise TimeoutException(
        f"Compose box not visible after {timeout}s ({context}). "
        "See DEBUG lines above in log."
    )


def _safe_click(driver: webdriver.Chrome, element: WebElement, *, force_js: bool = False) -> None:
    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center', inline: 'nearest'});",
        element,
    )
    time.sleep(0.35)
    if force_js:
        driver.execute_script("arguments[0].click();", element)
        return
    try:
        element.click()
    except (ElementClickInterceptedException, WebDriverException):
        driver.execute_script("arguments[0].click();", element)


def _open_row_clicks(
    driver: webdriver.Chrome,
    row: WebElement,
    logger: logging.Logger,
    log_system,
    *,
    attempt: int,
) -> bool:
    """Open chat via pointer/CDP/keyboard — JS-only clicks do not open WhatsApp Web."""
    focus_chat_list(driver, logger, log_system)
    target = _primary_row_target(row)
    css_hint = target.get_attribute("data-testid") or target.tag_name
    _debug(logger, log_system, f"open attempt {attempt} | primary target={css_hint!r}")
    for line in _row_debug_lines(row):
        _debug(logger, log_system, line)

    strategies: list[tuple[str, object]] = [
        ("ActionChains click", lambda: _pointer_click(driver, target)),
        ("CDP mouse click", lambda: _cdp_click(driver, target)),
        (
            "keyboard Enter on gridcell",
            lambda: ActionChains(driver)
            .move_to_element(target)
            .pause(0.1)
            .send_keys(Keys.ENTER)
            .perform(),
        ),
        ("JS click", lambda: driver.execute_script("arguments[0].click();", target)),
    ]

    for name, action in strategies:
        _debug(logger, log_system, f"open attempt {attempt} | trying {name}")
        try:
            action()
        except WebDriverException as exc:
            _debug(logger, log_system, f"  {name} failed: {type(exc).__name__}: {exc}")
            continue
        time.sleep(1.0)
        selected = row.get_attribute("aria-selected")
        _debug(
            logger,
            log_system,
            f"  after {name}: aria-selected={selected!r} "
            f"main={_main_panel_present(driver)} compose={_compose_present(driver)}",
        )
        if _conversation_open(driver):
            return True

    return False


def _scroll_list(driver: webdriver.Chrome, scroll_el: WebElement, offset: int) -> None:
    driver.execute_script(
        "arguments[0].scrollTop = arguments[0].scrollTop + arguments[1];",
        scroll_el,
        offset,
    )


def _at_list_bottom(driver: webdriver.Chrome, scroll_el: WebElement) -> bool:
    metrics = driver.execute_script(
        "return [arguments[0].scrollTop, arguments[0].scrollHeight, arguments[0].clientHeight];",
        scroll_el,
    )
    top, height, client = metrics
    return top + client >= height - 8


def _find_row_by_index(driver: webdriver.Chrome, index: int) -> WebElement | None:
    testid = f"list-item-{index}"
    try:
        return driver.find_element(
            By.CSS_SELECTOR,
            f'#pane-side div[role="row"][data-testid="{testid}"]',
        )
    except NoSuchElementException:
        return None


def _scroll_toward_row_index(
    driver: webdriver.Chrome, scroll_el: WebElement, index: int
) -> None:
    """Approximate scroll position for virtualized list-item-N rows (~85px each)."""
    driver.execute_script(
        "arguments[0].scrollTop = Math.max(0, arguments[1]);",
        scroll_el,
        max(0, index * 85 - 40),
    )
    time.sleep(0.25)


def _expected_chat_count(driver: webdriver.Chrome) -> int:
    grid = _chat_list_grid(driver)
    if grid is not None:
        try:
            count = int(grid.get_attribute("aria-rowcount") or "0")
            if count > 0:
                return count
        except ValueError:
            pass
    return config.FAVORITES_MAX_CHATS


def list_favourite_chats(
    driver: webdriver.Chrome,
    logger: logging.Logger,
    log_system,
) -> list[tuple[int, str]]:
    """
    Collect (list-item index, title) by scrolling each virtual row into view.
    A single-pass scan reuses DOM nodes and can assign wrong titles to indices.
    """
    scroll_el = _chat_list_scroll_element(driver)
    target_count = min(_expected_chat_count(driver), config.FAVORITES_MAX_CHATS)

    log_system(
        logger,
        f"scanning Favourites list in #pane-side (expect {target_count} chats)",
    )

    driver.execute_script("arguments[0].scrollTop = 0;", scroll_el)
    time.sleep(0.4)

    chats: list[tuple[int, str]] = []
    for idx in range(target_count):
        _scroll_toward_row_index(driver, scroll_el, idx)
        time.sleep(0.45)
        row = _find_row_by_index(driver, idx)
        if row is None:
            for _ in range(12):
                _scroll_list(driver, scroll_el, 120)
                time.sleep(0.15)
                row = _find_row_by_index(driver, idx)
                if row is not None:
                    break
        if row is None:
            log_system(logger, f"warning: list-item-{idx} not found while scanning")
            continue
        title = _title_from_row(row)
        if title:
            chats.append((idx, title))

    log_system(logger, f"collected {len(chats)} chat(s) (per-index scroll)")
    driver.execute_script("arguments[0].scrollTop = 0;", scroll_el)
    time.sleep(0.3)
    return chats


def open_chat_by_index(
    driver: webdriver.Chrome,
    row_index: int,
    chat_name: str,
    logger: logging.Logger,
    log_system,
) -> None:
    """Open list-item-N; scroll into view, click row, wait for compose box."""
    target = _normalize_title(chat_name)
    scroll_el = _chat_list_scroll_element(driver)
    _scroll_toward_row_index(driver, scroll_el, row_index)
    time.sleep(0.4)

    row = _find_row_by_index(driver, row_index)
    if row is None:
        for pass_num in range(50):
            _scroll_list(driver, scroll_el, config.FAVOURITES_SCROLL_STEP_PX)
            time.sleep(0.25)
            row = _find_row_by_index(driver, row_index)
            if row is not None:
                break
            if _at_list_bottom(driver, scroll_el):
                break

    if row is None:
        raise NoSuchElementException(
            f"Chat row list-item-{row_index} ({target!r}) not found after scrolling"
        )

    title = _title_from_row(row)
    if title and title != target:
        log_system(
            logger,
            f"list-item-{row_index} shows {title!r} (expected {target!r}); opening by index",
        )
    log_system(logger, f"opening list-item-{row_index} ({target})")
    _debug(logger, log_system, f"--- open list-item-{row_index} ({target}) ---")
    for line in _row_debug_lines(row):
        _debug(logger, log_system, line)
    try:
        scroll_top = driver.execute_script("return arguments[0].scrollTop;", scroll_el)
        _debug(logger, log_system, f"scrollTop before clicks={scroll_top}")
    except WebDriverException as exc:
        _debug(logger, log_system, f"scrollTop read failed: {exc}")

    for attempt in range(1, 4):
        if _open_row_clicks(
            driver, row, logger, log_system, attempt=attempt
        ):
            _wait_chat_open(
                driver,
                config.COMPOSE_WAIT_SECONDS,
                logger,
                log_system,
                context=f"list-item-{row_index}",
                scroll_el=scroll_el,
            )
            time.sleep(config.CHAT_LOAD_SECONDS)
            return
        _debug(
            logger,
            log_system,
            f"open attempt {attempt} failed — compose still hidden; retrying",
        )
        for line in _page_debug_snapshot(driver, scroll_el):
            _debug(logger, log_system, line)
        time.sleep(0.6)

    _debug(logger, log_system, "all click attempts failed; final wait for compose")
    _wait_chat_open(
        driver,
        config.COMPOSE_WAIT_SECONDS,
        logger,
        log_system,
        context=f"list-item-{row_index} final",
        scroll_el=scroll_el,
    )
    time.sleep(config.CHAT_LOAD_SECONDS)


def return_to_chat_list(driver: webdriver.Chrome) -> None:
    """Close open chat panel so the left list is clickable (never re-click Favourites)."""
    for _ in range(2):
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        time.sleep(0.2)

    if sel.COMPOSE_BOX:
        try:
            WebDriverWait(driver, 4).until(
                EC.invisibility_of_element_located(sel.COMPOSE_BOX[0])
            )
        except TimeoutException:
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
            time.sleep(0.2)

    try:
        pane = driver.find_element(By.ID, "pane-side")
        driver.execute_script(
            """
            const pane = arguments[0];
            const r = pane.getBoundingClientRect();
            const x = r.left + 24;
            const y = r.top + Math.min(120, r.height * 0.2);
            const el = document.elementFromPoint(x, y);
            if (el) el.click();
            else pane.click();
            """,
            pane,
        )
    except NoSuchElementException:
        pass
    time.sleep(0.4)


def _is_mac() -> bool:
    import platform

    return platform.system() == "Darwin"


def send_message_in_open_chat(driver: webdriver.Chrome, message: str) -> None:
    if not sel.COMPOSE_BOX:
        raise RuntimeError("COMPOSE_BOX selectors missing — provide DOM item 5.")
    box = _wait_present(driver, config.COMPOSE_WAIT_SECONDS, *sel.COMPOSE_BOX)
    driver.execute_script("arguments[0].focus();", box)
    _safe_click(driver, box, force_js=True)
    time.sleep(0.25)

    pyperclip.copy(message)
    modifier = Keys.COMMAND if _is_mac() else Keys.CONTROL
    ActionChains(driver).click(box).key_down(modifier).send_keys("v").key_up(modifier).perform()
    time.sleep(0.4)

    if sel.SEND_BUTTON:
        try:
            send_btn = _wait_clickable(driver, 8, *sel.SEND_BUTTON)
            _safe_click(driver, send_btn, force_js=True)
        except TimeoutException:
            box.send_keys(Keys.ENTER)
    else:
        box.send_keys(Keys.ENTER)

    time.sleep(config.SEND_PAUSE_SECONDS)


def send_to_favorites(
    logger: logging.Logger,
    message: str,
    *,
    run_label: str = "",
    log_system,
    log_event,
) -> dict[str, int]:
    driver = create_driver()
    sent = 0
    failed = 0
    prefix = f"{run_label} " if run_label else ""

    try:
        driver.get("https://web.whatsapp.com")
        prepare_browser_window(driver, logger, log_system)
        wait_for_whatsapp_ready(driver, logger, log_system)
        click_favourites_filter(driver, logger, log_system)
        chats = list_favourite_chats(driver, logger, log_system)

        if not chats:
            raise RuntimeError(
                "No chats found under Favourites. Pin your groups in WhatsApp Web."
            )

        log_system(
            logger,
            f"found {len(chats)} favourite chat(s): "
            + ", ".join(f"{name} [#{idx}]" for idx, name in chats),
        )

        for index, (row_index, name) in enumerate(chats):
            log_system(logger, f"chat {index + 1}/{len(chats)} — {name}")
            for attempt in (1, 2):
                try:
                    if index > 0 or attempt > 1:
                        return_to_chat_list(driver)
                    open_chat_by_index(driver, row_index, name, logger, log_system)
                    send_message_in_open_chat(driver, message)
                    log_event(logger, name, f"{prefix}sent".strip())
                    sent += 1
                    break
                except Exception as exc:
                    err = f"{type(exc).__name__}: {exc}"
                    if attempt == 1:
                        log_event(logger, name, f"{prefix}retry".strip(), err)
                        time.sleep(config.RETRY_DELAY_SECONDS)
                    else:
                        log_event(logger, name, f"{prefix}failed".strip(), err)
                        failed += 1

            if index < len(chats) - 1:
                time.sleep(
                    random.uniform(
                        config.DELAY_BETWEEN_GROUPS_MIN,
                        config.DELAY_BETWEEN_GROUPS_MAX,
                    )
                )

    finally:
        if config.SELENIUM_CLOSE_BROWSER:
            driver.quit()
        else:
            log_system(logger, "browser left open (SELENIUM_CLOSE_BROWSER=false)")

    return {"sent": sent, "failed": failed}
