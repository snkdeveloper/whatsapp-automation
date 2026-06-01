"""
WhatsApp Web selectors from user-provided DOM (do not guess).

Paste each Inspect → Copy outerHTML into the matching section when updating.
"""

from selenium.webdriver.common.by import By

# --- 1. Favourites filter (provided) ---
FAVOURITES_FILTER: list[tuple[str, str]] = [
    (
        By.XPATH,
        '//div[@data-testid="filter-button"]//button[@role="tab"][.//span[contains(text(),"Favourites")]]',
    ),
    (By.CSS_SELECTOR, 'div[data-testid="filter-button"] button#label_item_2'),
]

# --- 7. Chat list container (provided — full pane-side list) ---
# #pane-side > [data-testid="chat-list"] > div[aria-label="Chat list"][role="grid"][aria-rowcount="9"]
CHAT_LIST_READY: list[tuple[str, str]] = [
    (By.CSS_SELECTOR, 'div[aria-label="Chat list"][role="grid"]'),
    (By.CSS_SELECTOR, '[data-testid="chat-list"]'),
    (By.ID, "pane-side"),
]

CHAT_LIST_GRID: list[tuple[str, str]] = [
    (By.CSS_SELECTOR, 'div[aria-label="Chat list"][role="grid"]'),
]

# Scrollable sidebar (user: #pane-side data-scrolltracepolicy="wa.web.chatlist")
CHAT_LIST_SCROLL: list[tuple[str, str]] = [
    (By.ID, "pane-side"),
    (By.CSS_SELECTOR, '#pane-side[data-scrolltracepolicy="wa.web.chatlist"]'),
]

# --- 2. Chat row (provided 2026-06-01) ---
# div[role="row"][data-testid="list-item-0"] > div[role="gridcell"][tabindex="0"] >
#   div[data-testid="cell-frame-container"] > ... > div[data-testid="cell-frame-title"] span[title]
CHAT_ROW: list[tuple[str, str]] = [
    (By.CSS_SELECTOR, '#pane-side div[role="row"][data-testid^="list-item-"]'),
    (
        By.CSS_SELECTOR,
        'div[aria-label="Chat list"] div[role="row"][data-testid^="list-item-"]',
    ),
]

# Click targets inside row (user DOM — gridcell wraps container)
CHAT_ROW_OPEN_TARGETS: tuple[str, ...] = (
    'div[role="gridcell"][tabindex="0"]',
    '[data-testid="cell-frame-container"]',
    'div[data-testid="cell-frame-title"]',
)

CHAT_ROW_GRIDCELL: tuple[str, ...] = (
    'div[role="gridcell"][tabindex="0"]',
)

# --- 3. Chat title inside a row (provided) ---
CHAT_TITLE_IN_ROW: tuple[str, ...] = (
    'div[data-testid="cell-frame-title"] span[title]',
    'div[data-testid="cell-frame-label"] span[title]',
)

CHAT_TITLE: list[tuple[str, str]] = [
    (
        By.CSS_SELECTOR,
        '#pane-side div[data-testid="cell-frame-title"] span[title]',
    ),
]

SEARCH_BOX: list[tuple[str, str]] = []

# --- 5. Compose box (provided 2026-06-01) ---
# div.lexical-rich-text-input > div[data-testid="conversation-compose-box-input"]
#   contenteditable role=textbox tabindex=10 data-tab=10
COMPOSE_BOX: list[tuple[str, str]] = [
    (
        By.CSS_SELECTOR,
        'div[data-testid="conversation-compose-box-input"][contenteditable="true"][role="textbox"]',
    ),
    (
        By.CSS_SELECTOR,
        'div.lexical-rich-text-input div[data-testid="conversation-compose-box-input"]',
    ),
    (By.CSS_SELECTOR, 'div[data-testid="conversation-compose-box-input"][contenteditable="true"]'),
    (By.CSS_SELECTOR, 'div.lexical-rich-text-input div[contenteditable="true"][role="textbox"]'),
]

# Right panel visible when a chat is open
CONVERSATION_MAIN: list[tuple[str, str]] = [
    (By.CSS_SELECTOR, "#main"),
    (By.CSS_SELECTOR, '[data-testid="conversation-panel-body"]'),
]

# --- 6. Send button (provided 2026-06-01) ---
# button[data-tab="11"][aria-label="Send"]
SEND_BUTTON: list[tuple[str, str]] = [
    (By.CSS_SELECTOR, 'button[aria-label="Send"][data-tab="11"]'),
    (By.CSS_SELECTOR, 'button[aria-label="Send"]'),
]
