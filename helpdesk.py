# ============================================================
# HELPDESK — Customer ↔ Admin Ticketing System
#
# FIXED: All `dict(row)` calls now work because every cursor
# uses `sqlite3.Row` as the row factory. The `_get_connection()`
# helper sets it globally for the whole module.
# ============================================================

import sqlite3
from datetime import datetime

from config import DATABASE_FILE


# ============================================================
# CONSTANTS
# ============================================================

HELP_CATEGORIES = [
    "Fraud / Unauthorized Transaction",
    "Card Blocked / Unblocked",
    "Credit Limit Issue",
    "Nominee / Alert Problem",
    "KYC Verification",
    "Login / Password",
    "Billing / Charges",
    "App Bug / Error",
    "Feature Request",
    "Other",
]

HELP_PRIORITIES = ["LOW", "NORMAL", "HIGH", "URGENT"]

HELP_STATUSES = ["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"]


# ============================================================
# CONNECTION HELPER — sets row_factory so dict(row) always works
# ============================================================

def _get_connection():
    conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row       # ← CRITICAL FIX
    return conn


# ============================================================
# INIT
# ============================================================

def initialize_helpdesk_db():
    conn = _get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS help_tickets (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id       TEXT UNIQUE NOT NULL,
            customer_id     TEXT NOT NULL,
            user_id         TEXT,
            customer_name   TEXT,
            customer_email  TEXT,
            category        TEXT NOT NULL,
            subject         TEXT NOT NULL,
            description     TEXT NOT NULL,
            priority        TEXT DEFAULT 'NORMAL',
            status          TEXT DEFAULT 'OPEN',
            rating          INTEGER,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS help_ticket_messages (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id       TEXT NOT NULL,
            author_id       TEXT,
            author_role     TEXT NOT NULL,
            author_name     TEXT,
            message         TEXT NOT NULL,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS help_ticket_events (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id       TEXT NOT NULL,
            event_type      TEXT NOT NULL,
            actor_id        TEXT,
            actor_role      TEXT,
            details         TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_help_tickets_customer "
        "ON help_tickets(customer_id)"
    )
    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_help_messages_ticket "
        "ON help_ticket_messages(ticket_id)"
    )

    conn.commit()
    conn.close()


# ============================================================
# CREATE
# ============================================================

def create_help_ticket(
    customer_id,
    user_id,
    customer_name,
    customer_email,
    category,
    subject,
    description,
    priority="NORMAL",
):
    """
    Create a new help ticket.

    Returns:
        (ticket_dict, None)      on success
        (None, error_message)    on failure
    """
    # ---- Validate ----
    if not subject or not str(subject).strip():
        return None, "Subject is required."
    if not description or not str(description).strip():
        return None, "Description is required."

    if category not in HELP_CATEGORIES:
        return None, f"Invalid category: {category}"
    if priority not in HELP_PRIORITIES:
        priority = "NORMAL"

    conn = _get_connection()
    cur = conn.cursor()

    try:
        cur.execute("SELECT MAX(rowid) FROM help_tickets")
        _max_row = cur.fetchone()
        n = (_max_row[0] if _max_row and _max_row[0] else 0) + 1
        ticket_id = f"TKT{n:08d}"

        now = datetime.now().isoformat(timespec="seconds")

        cur.execute(
            """
            INSERT INTO help_tickets (
                ticket_id, customer_id, user_id,
                customer_name, customer_email,
                category, subject, description,
                priority, status,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticket_id, customer_id, user_id,
                customer_name or "", customer_email or "",
                category, subject.strip(), description.strip(),
                priority, "OPEN",
                now, now,
            ),
        )

        try:
            cur.execute(
                """
                INSERT INTO help_ticket_events
                (ticket_id, event_type, actor_id, actor_role,
                 details, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket_id, "CREATED", user_id, "customer",
                    f"Ticket created by {customer_name}",
                    now,
                ),
            )
        except Exception:
            pass

        conn.commit()

        cur.execute(
            "SELECT * FROM help_tickets WHERE ticket_id = ?",
            (ticket_id,),
        )
        row = cur.fetchone()

        if not row:
            conn.close()
            return None, "Ticket was created but could not be retrieved."

        ticket = dict(row)
        conn.close()
        return ticket, None

    except Exception as e:
        try:
            conn.close()
        except Exception:
            pass
        return None, f"Failed to create ticket: {e}"


# ============================================================
# READ
# ============================================================

def get_ticket(ticket_id):
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM help_tickets WHERE ticket_id = ?",
        (str(ticket_id),),
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def list_tickets_for_customer(customer_id, limit=200):
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM help_tickets
        WHERE customer_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (str(customer_id), int(limit)),
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def list_all_tickets(limit=500, status_filter=None):
    conn = _get_connection()
    cur = conn.cursor()

    if status_filter and status_filter != "All":
        cur.execute(
            """
            SELECT * FROM help_tickets
            WHERE status = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (status_filter, int(limit)),
        )
    else:
        cur.execute(
            """
            SELECT * FROM help_tickets
            ORDER BY id DESC
            LIMIT ?
            """,
            (int(limit),),
        )

    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_ticket_counts():
    conn = _get_connection()
    cur = conn.cursor()

    counts = {
        "TOTAL": 0,
        "OPEN": 0,
        "IN_PROGRESS": 0,
        "RESOLVED": 0,
        "CLOSED": 0,
    }

    try:
        cur.execute("SELECT COUNT(*) FROM help_tickets")
        counts["TOTAL"] = cur.fetchone()[0] or 0

        for status in HELP_STATUSES:
            cur.execute(
                "SELECT COUNT(*) FROM help_tickets WHERE status = ?",
                (status,),
            )
            counts[status] = cur.fetchone()[0] or 0
    except Exception:
        pass
    finally:
        conn.close()

    return counts


def get_ticket_messages(ticket_id):
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM help_ticket_messages
        WHERE ticket_id = ?
        ORDER BY id ASC
        """,
        (str(ticket_id),),
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_ticket_events(ticket_id):
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM help_ticket_events
        WHERE ticket_id = ?
        ORDER BY id ASC
        """,
        (str(ticket_id),),
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


# ============================================================
# UPDATE
# ============================================================

def add_ticket_message(
    ticket_id,
    author_id,
    author_role,
    author_name,
    message,
):
    if not message or not str(message).strip():
        return False, "Message cannot be empty."

    conn = _get_connection()
    cur = conn.cursor()

    try:
        now = datetime.now().isoformat(timespec="seconds")

        cur.execute(
            """
            INSERT INTO help_ticket_messages
            (ticket_id, author_id, author_role,
             author_name, message, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                str(ticket_id), str(author_id), author_role,
                author_name or "", str(message).strip(), now,
            ),
        )

        cur.execute(
            """
            UPDATE help_tickets
            SET updated_at = ?
            WHERE ticket_id = ?
            """,
            (now, str(ticket_id)),
        )

        try:
            cur.execute(
                """
                INSERT INTO help_ticket_events
                (ticket_id, event_type, actor_id, actor_role,
                 details, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(ticket_id), "MESSAGE_ADDED",
                    str(author_id), author_role,
                    f"{author_role.title()} replied",
                    now,
                ),
            )
        except Exception:
            pass

        conn.commit()
        return True, "Message sent."

    except Exception as e:
        return False, f"Failed to send message: {e}"
    finally:
        conn.close()


def update_ticket_status(
    ticket_id,
    new_status,
    actor_id,
    note=None,
):
    if new_status not in HELP_STATUSES:
        return False, f"Invalid status: {new_status}"

    conn = _get_connection()
    cur = conn.cursor()

    try:
        now = datetime.now().isoformat(timespec="seconds")

        cur.execute(
            """
            UPDATE help_tickets
            SET status = ?, updated_at = ?
            WHERE ticket_id = ?
            """,
            (new_status, now, str(ticket_id)),
        )

        try:
            cur.execute(
                """
                INSERT INTO help_ticket_events
                (ticket_id, event_type, actor_id, actor_role,
                 details, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(ticket_id), "STATUS_CHANGED",
                    str(actor_id), "admin",
                    f"Status → {new_status}"
                    + (f" — {note}" if note else ""),
                    now,
                ),
            )
        except Exception:
            pass

        conn.commit()
        return True, f"Status updated to {new_status}."

    except Exception as e:
        return False, f"Failed to update status: {e}"
    finally:
        conn.close()


def set_ticket_priority(ticket_id, new_priority, actor_id):
    if new_priority not in HELP_PRIORITIES:
        return False, f"Invalid priority: {new_priority}"

    conn = _get_connection()
    cur = conn.cursor()

    try:
        now = datetime.now().isoformat(timespec="seconds")

        cur.execute(
            """
            UPDATE help_tickets
            SET priority = ?, updated_at = ?
            WHERE ticket_id = ?
            """,
            (new_priority, now, str(ticket_id)),
        )

        try:
            cur.execute(
                """
                INSERT INTO help_ticket_events
                (ticket_id, event_type, actor_id, actor_role,
                 details, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(ticket_id), "PRIORITY_CHANGED",
                    str(actor_id), "admin",
                    f"Priority → {new_priority}",
                    now,
                ),
            )
        except Exception:
            pass

        conn.commit()
        return True, f"Priority updated to {new_priority}."

    except Exception as e:
        return False, f"Failed to update priority: {e}"
    finally:
        conn.close()


def set_ticket_rating(ticket_id, rating, customer_id):
    try:
        rating = int(rating)
    except Exception:
        return False, "Rating must be a number between 1 and 5."

    if rating < 1 or rating > 5:
        return False, "Rating must be between 1 and 5."

    conn = _get_connection()
    cur = conn.cursor()

    try:
        cur.execute(
            "SELECT customer_id, status FROM help_tickets "
            "WHERE ticket_id = ?",
            (str(ticket_id),),
        )
        row = cur.fetchone()

        if not row:
            return False, "Ticket not found."

        if str(row["customer_id"]) != str(customer_id):
            return False, "You can only rate your own tickets."

        if row["status"] != "RESOLVED":
            return False, "You can only rate resolved tickets."

        now = datetime.now().isoformat(timespec="seconds")

        cur.execute(
            """
            UPDATE help_tickets
            SET rating = ?, updated_at = ?
            WHERE ticket_id = ?
            """,
            (rating, now, str(ticket_id)),
        )

        try:
            cur.execute(
                """
                INSERT INTO help_ticket_events
                (ticket_id, event_type, actor_id, actor_role,
                 details, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(ticket_id), "RATED",
                    str(customer_id), "customer",
                    f"Customer rated {rating}/5",
                    now,
                ),
            )
        except Exception:
            pass

        conn.commit()
        return True, f"Thank you! Rating {rating}/5 saved."

    except Exception as e:
        return False, f"Failed to save rating: {e}"
    finally:
        conn.close()