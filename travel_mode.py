# ============================================================
# TRAVEL MODE
# Customer declares destination + date range → location-based
# fraud risk is REDUCED (but not eliminated) during that window.
# ============================================================

import sqlite3
from datetime import datetime, date

TRAVEL_MODE_DB = "travel_mode.db"


def _get_connection():
    return sqlite3.connect(TRAVEL_MODE_DB, check_same_thread=False)


# ============================================================
# INITIALIZATION
# ============================================================

def initialize_travel_mode_db():
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS travel_mode (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id    TEXT NOT NULL,
            destination    TEXT NOT NULL,
            start_date     TEXT NOT NULL,
            end_date       TEXT NOT NULL,
            is_active      INTEGER DEFAULT 1,
            created_at     TEXT DEFAULT CURRENT_TIMESTAMP,
            deactivated_at TEXT
        )
        """
    )
    conn.commit()
    conn.close()


# ============================================================
# HELPERS
# ============================================================

def _parse_date(value):
    """Accept date | datetime | ISO string. Return date or None."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.fromisoformat(str(value)[:10]).date()
    except Exception:
        return None


def _normalize_text(text):
    return str(text or "").strip().lower()


# ============================================================
# ACTIVATE / DEACTIVATE
# ============================================================

def activate_travel_mode(customer_id, destination, start_date, end_date):
    """
    Create a new Travel Mode record.

    Returns (ok: bool, message: str).
    """
    customer_id = str(customer_id or "").strip()
    destination = str(destination or "").strip()
    start_d = _parse_date(start_date)
    end_d = _parse_date(end_date)

    if not customer_id:
        return False, "Customer ID is required."
    if not destination:
        return False, "Travel destination is required."
    if start_d is None or end_d is None:
        return False, "Both travel start and end dates are required."
    if end_d < start_d:
        return False, "End date must be on or after the start date."
    if end_d < date.today():
        return False, "End date must be in the future."

    # Deactivate any existing active rows (only one active per customer)
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE travel_mode
        SET is_active = 0, deactivated_at = ?
        WHERE customer_id = ? AND is_active = 1
        """,
        (datetime.utcnow().isoformat(), customer_id)
    )

    cur.execute(
        """
        INSERT INTO travel_mode
            (customer_id, destination, start_date, end_date, is_active)
        VALUES (?, ?, ?, ?, 1)
        """,
        (customer_id, destination, start_d.isoformat(), end_d.isoformat())
    )
    conn.commit()
    conn.close()

    return True, (
        f"Travel Mode enabled for {destination} "
        f"({start_d.isoformat()} → {end_d.isoformat()})."
    )


def deactivate_travel_mode(customer_id):
    """Manually turn off Travel Mode for a customer."""
    customer_id = str(customer_id or "").strip()
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE travel_mode
        SET is_active = 0, deactivated_at = ?
        WHERE customer_id = ? AND is_active = 1
        """,
        (datetime.utcnow().isoformat(), customer_id)
    )
    changed = cur.rowcount > 0
    conn.commit()
    conn.close()
    if changed:
        return True, "Travel Mode disabled."
    return False, "No active Travel Mode found."


# ============================================================
# READ
# ============================================================

def get_travel_mode(customer_id):
    """
    Return the currently-active travel mode row (dict) if any,
    automatically marking expired rows inactive.
    Returns None if no active travel mode.
    """
    customer_id = str(customer_id or "").strip()
    today = date.today()

    conn = _get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM travel_mode
        WHERE customer_id = ? AND is_active = 1
        ORDER BY id DESC
        LIMIT 1
        """,
        (customer_id,)
    )
    row = cur.fetchone()

    if not row:
        conn.close()
        return None

    req = dict(row)
    end_d = _parse_date(req.get("end_date"))

    # Auto-expire
    if end_d is not None and end_d < today:
        cur.execute(
            """
            UPDATE travel_mode
            SET is_active = 0, deactivated_at = ?
            WHERE id = ?
            """,
            (datetime.utcnow().isoformat(), req["id"])
        )
        conn.commit()
        conn.close()
        return None

    conn.close()
    return req


def is_travel_mode_active(customer_id):
    return get_travel_mode(customer_id) is not None


def get_all_active_travel_modes():
    """Admin view — every currently active (non-expired) travel mode."""
    today = date.today()
    conn = _get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM travel_mode WHERE is_active = 1 ORDER BY id DESC"
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()

    # Filter out expired rows
    active = []
    for r in rows:
        end_d = _parse_date(r.get("end_date"))
        if end_d and end_d >= today:
            active.append(r)
    return active


def get_travel_history(customer_id, limit=50):
    """Full travel history for a customer (for UI display)."""
    customer_id = str(customer_id or "").strip()
    conn = _get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM travel_mode
        WHERE customer_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (customer_id, int(limit))
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


# ============================================================
# FRAUD-ENGINE INTEGRATION
# ============================================================

def evaluate_travel_context(customer_id, transaction_location,
                             transaction_time=None):
    """
    Evaluate whether a transaction falls inside the customer's declared
    Travel Mode window and destination.

    Returns dict:
        active              : bool  — is travel mode currently on
        destination         : str
        start_date          : str | None
        end_date            : str | None
        within_window       : bool  — txn date is inside [start, end]
        location_matches    : bool  — txn location fuzzy-matches destination
        location_boost      : float — 0..1, how much to REDUCE location score
        reason              : str   — human-readable summary
    """

    result = {
        "active": False,
        "destination": "",
        "start_date": None,
        "end_date": None,
        "within_window": False,
        "location_matches": False,
        "location_boost": 0.0,
        "reason": "",
    }

    tm = get_travel_mode(customer_id)
    if not tm:
        return result

    result["active"] = True
    result["destination"] = tm["destination"]
    result["start_date"] = tm["start_date"]
    result["end_date"] = tm["end_date"]

    # Determine transaction date
    txn_date = _parse_date(transaction_time) or date.today()
    start_d = _parse_date(tm["start_date"])
    end_d = _parse_date(tm["end_date"])

    within_window = (
        start_d is not None
        and end_d is not None
        and start_d <= txn_date <= end_d
    )
    result["within_window"] = within_window

    # Fuzzy location match: destination is a substring of txn_location
    # or vice-versa (case-insensitive). Handles "Mumbai" vs "Mumbai, India"
    dest_norm = _normalize_text(tm["destination"])
    loc_norm = _normalize_text(transaction_location)
    loc_matches = (
        bool(dest_norm) and bool(loc_norm) and (
            dest_norm in loc_norm
            or loc_norm in dest_norm
        )
    )
    result["location_matches"] = loc_matches

    # Compute risk reduction (location_boost)
    # - Both window AND location match    → 1.0 (full 80% reduction)
    # - Only location matches             → 0.5 (50% reduction)
    # - Only inside window                → 0.3 (30% reduction)
    # - Neither                           → 0.0 (no reduction)
    if within_window and loc_matches:
        boost = 1.0
        reason = (
            f"Travel Mode: transaction in {transaction_location} falls "
            f"within declared destination '{tm['destination']}' and "
            f"travel window ({tm['start_date']} → {tm['end_date']})."
        )
    elif loc_matches:
        boost = 0.5
        reason = (
            f"Travel Mode: transaction location matches destination "
            f"'{tm['destination']}', but date is outside declared window."
        )
    elif within_window:
        boost = 0.3
        reason = (
            f"Travel Mode: transaction date is inside travel window, "
            f"but location '{transaction_location}' differs from "
            f"declared destination '{tm['destination']}'."
        )
    else:
        boost = 0.0
        reason = (
            f"Travel Mode active ({tm['destination']}, "
            f"{tm['start_date']} → {tm['end_date']}), but transaction "
            f"is OUTSIDE the declared destination and/or travel dates."
        )

    result["location_boost"] = boost
    result["reason"] = reason
    return result