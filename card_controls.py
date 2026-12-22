# ============================================================
# card_controls.py
# Card block/unblock + domestic/international transaction controls
# ============================================================

import sqlite3
from datetime import datetime

from config import DATABASE_FILE


BLOCK_REASONS = [
    "Lost card",
    "Stolen card",
    "Suspected fraud",
    "Suspicious activity",
    "Travelling",
    "Other",
]

INTL_ALLOWED_REGIONS = [
    "All regions",
    "Asia",
    "Europe",
    "North America",
    "South America",
    "Africa",
    "Oceania",
    "Middle East",
]


# ============================================================
# INIT
# ============================================================

def initialize_card_controls_db():
    conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False)
    cur = conn.cursor()

    # ---------- current card state ----------
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS card_state (
            customer_id           TEXT PRIMARY KEY,
            is_blocked            INTEGER DEFAULT 0,
            block_reason          TEXT,
            blocked_at            TEXT,
            blocked_by            TEXT,
            domestic_enabled      INTEGER DEFAULT 1,
            international_enabled INTEGER DEFAULT 0,
            intl_region_policy    TEXT DEFAULT 'All regions',
            last_updated          TEXT NOT NULL,
            updated_by            TEXT
        )
        """
    )

    # ---------- audit log ----------
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS card_control_events (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id   TEXT NOT NULL,
            event_type    TEXT NOT NULL,
            details       TEXT,
            actor         TEXT,
            created_at    TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_cce_customer
        ON card_control_events(customer_id, created_at)
        """
    )

    conn.commit()
    conn.close()


# ============================================================
# INTERNAL HELPERS
# ============================================================

def _ensure_row(customer_id: str):
    """Make sure a row exists for this customer."""
    initialize_card_controls_db()

    customer_id = str(customer_id).strip()

    conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False)
    cur = conn.cursor()

    cur.execute(
        "SELECT customer_id FROM card_state WHERE customer_id = ?",
        (customer_id,)
    )
    if cur.fetchone() is None:
        cur.execute(
            """
            INSERT INTO card_state
            (customer_id, is_blocked, domestic_enabled,
             international_enabled, intl_region_policy,
             last_updated, updated_by)
            VALUES (?, 0, 1, 0, 'All regions', ?, 'SYSTEM')
            """,
            (customer_id, datetime.utcnow().isoformat())
        )
        conn.commit()

    conn.close()


def _log_event(customer_id, event_type, details, actor):
    initialize_card_controls_db()

    conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO card_control_events
        (customer_id, event_type, details, actor, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            str(customer_id).strip(),
            str(event_type),
            str(details or ""),
            str(actor or "SYSTEM"),
            datetime.utcnow().isoformat(),
        )
    )
    conn.commit()
    conn.close()


# ============================================================
# STATE GETTERS
# ============================================================

def get_card_state(customer_id: str) -> dict:
    """Return full card control state dict for a customer."""
    _ensure_row(customer_id)

    customer_id = str(customer_id).strip()

    conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM card_state WHERE customer_id = ?",
        (customer_id,)
    )
    row = cur.fetchone()
    conn.close()

    if row is None:
        return {
            "is_blocked": False,
            "block_reason": None,
            "blocked_at": None,
            "blocked_by": None,
            "domestic_enabled": True,
            "international_enabled": False,
            "intl_region_policy": "All regions",
            "last_updated": None,
            "updated_by": None,
        }

    return dict(row)


def is_card_blocked(customer_id: str) -> bool:
    return bool(get_card_state(customer_id)["is_blocked"])


def is_domestic_enabled(customer_id: str) -> bool:
    return bool(get_card_state(customer_id)["domestic_enabled"])


def is_international_enabled(customer_id: str) -> bool:
    return bool(get_card_state(customer_id)["international_enabled"])


# ============================================================
# MUTATIONS
# ============================================================

def block_card(customer_id: str, reason: str, actor: str = "customer"):
    """Temporarily block a card."""
    _ensure_row(customer_id)

    customer_id = str(customer_id).strip()
    reason = (reason or "Other").strip()

    conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE card_state
        SET is_blocked = 1,
            block_reason = ?,
            blocked_at = ?,
            blocked_by = ?,
            last_updated = ?,
            updated_by = ?
        WHERE customer_id = ?
        """,
        (
            reason,
            datetime.utcnow().isoformat(),
            str(actor),
            datetime.utcnow().isoformat(),
            str(actor),
            customer_id,
        )
    )
    conn.commit()
    conn.close()

    _log_event(customer_id, "CARD_BLOCKED", f"Reason: {reason}", actor)
    return True, f"Card blocked. Reason: {reason}"


def unblock_card(customer_id: str, actor: str = "customer"):
    """Unblock a card."""
    _ensure_row(customer_id)

    customer_id = str(customer_id).strip()

    conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE card_state
        SET is_blocked = 0,
            block_reason = NULL,
            blocked_at = NULL,
            blocked_by = NULL,
            last_updated = ?,
            updated_by = ?
        WHERE customer_id = ?
        """,
        (
            datetime.utcnow().isoformat(),
            str(actor),
            customer_id,
        )
    )
    conn.commit()
    conn.close()

    _log_event(customer_id, "CARD_UNBLOCKED", "Card reactivated", actor)
    return True, "Card unblocked successfully."


def set_domestic_enabled(customer_id: str, enabled: bool, actor: str = "customer"):
    _ensure_row(customer_id)

    customer_id = str(customer_id).strip()
    enabled = bool(enabled)

    conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE card_state
        SET domestic_enabled = ?,
            last_updated = ?,
            updated_by = ?
        WHERE customer_id = ?
        """,
        (int(enabled), datetime.utcnow().isoformat(), str(actor), customer_id)
    )
    conn.commit()
    conn.close()

    _log_event(
        customer_id,
        "DOMESTIC_TOGGLED",
        f"Enabled={enabled}",
        actor,
    )
    return True, f"Domestic transactions {'enabled' if enabled else 'disabled'}."


def set_international_enabled(
    customer_id: str,
    enabled: bool,
    region_policy: str = "All regions",
    actor: str = "customer",
):
    _ensure_row(customer_id)

    customer_id = str(customer_id).strip()
    enabled = bool(enabled)
    region_policy = (region_policy or "All regions").strip()

    conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE card_state
        SET international_enabled = ?,
            intl_region_policy = ?,
            last_updated = ?,
            updated_by = ?
        WHERE customer_id = ?
        """,
        (
            int(enabled),
            region_policy,
            datetime.utcnow().isoformat(),
            str(actor),
            customer_id,
        )
    )
    conn.commit()
    conn.close()

    _log_event(
        customer_id,
        "INTERNATIONAL_TOGGLED",
        f"Enabled={enabled}; Region={region_policy}",
        actor,
    )
    return (
        True,
        f"International transactions "
        f"{'enabled' if enabled else 'disabled'}"
        + (f" ({region_policy})" if enabled else "") + "."
    )


# ============================================================
# AUDIT LOG
# ============================================================

def get_card_control_events(customer_id: str, limit: int = 50) -> list:
    initialize_card_controls_db()

    conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM card_control_events
        WHERE customer_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (str(customer_id).strip(), int(limit))
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


# ============================================================
# TRANSACTION GATING
# ============================================================

def is_transaction_allowed(
    customer_id: str,
    is_international: bool = False,
):
    """
    Returns (allowed: bool, reason: str).
    Used by fraud pipeline to block transactions at the gate.
    """
    state = get_card_state(customer_id)

    if state["is_blocked"]:
        return False, f"Card blocked — {state.get('block_reason') or 'no reason given'}"

    if not state["domestic_enabled"] and not is_international:
        return False, "Domestic transactions are disabled for this card"

    if not state["international_enabled"] and is_international:
        return False, "International transactions are disabled for this card"

    return True, "OK"