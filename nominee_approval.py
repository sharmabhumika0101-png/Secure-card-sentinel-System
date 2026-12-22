# ============================================================
# NOMINEE APPROVAL WORKFLOW
# Customer submits nominee change → pending → admin approves
#
# Enforces:
#   - Max 2 nominees.
#   - Authority percentages must total exactly 100%.
#   - Duplicate request prevention per (customer, type, email).
#   - Nominees start in PENDING verification; admin must
#     approve their KYC before they receive any alerts.
# ============================================================

import sqlite3
from datetime import datetime

NOMINEE_APPROVAL_DB = "nominee_approval.db"

REQUEST_TYPES = ["ADD", "UPDATE", "DELETE"]
REQUEST_STATUSES = ["PENDING", "APPROVED", "REJECTED", "CANCELLED"]

MAX_NOMINEES = 2


def _get_connection():
    return sqlite3.connect(NOMINEE_APPROVAL_DB, check_same_thread=False)


def initialize_nominee_approval_db():
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS nominee_requests (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id     TEXT NOT NULL,
            user_id         TEXT NOT NULL,
            request_type    TEXT NOT NULL,
            nominee_name    TEXT NOT NULL,
            nominee_email   TEXT NOT NULL,
            relationship    TEXT,
            percentage_share INTEGER DEFAULT 0,
            partner_share    INTEGER DEFAULT 0,
            reason          TEXT,
            -- NEW: full KYC fields carried on the request
            mobile_number        TEXT,
            date_of_birth        TEXT,
            residential_address  TEXT,
            govt_id_type         TEXT,
            govt_id_number       TEXT,
            status          TEXT DEFAULT 'PENDING',
            decided_by      TEXT,
            decision_note   TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            decided_at      TEXT
        )
        """
    )

    cur.execute("PRAGMA table_info(nominee_requests)")
    cols = {row[1] for row in cur.fetchall()}

    for col, ddl in [
        ("percentage_share", "percentage_share INTEGER DEFAULT 0"),
        ("partner_share", "partner_share INTEGER DEFAULT 0"),
        ("mobile_number", "mobile_number TEXT"),
        ("date_of_birth", "date_of_birth TEXT"),
        ("residential_address", "residential_address TEXT"),
        ("govt_id_type", "govt_id_type TEXT"),
        ("govt_id_number", "govt_id_number TEXT"),
    ]:
        if col not in cols:
            try:
                cur.execute(
                    f"ALTER TABLE nominee_requests ADD COLUMN {ddl}"
                )
            except sqlite3.OperationalError:
                pass

    conn.commit()
    conn.close()


def _active_nominees(customer_id):
    from database import get_nominees
    df = get_nominees(customer_id)
    return [] if df.empty else df.to_dict("records")


def _active_nominee_count(customer_id):
    return len(_active_nominees(customer_id))


# ============================================================
# DUPLICATE DETECTION
# ============================================================

def find_pending_duplicate(customer_id, request_type, nominee_email):
    conn = _get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM nominee_requests
        WHERE customer_id = ?
          AND status = 'PENDING'
          AND request_type = ?
          AND LOWER(nominee_email) = LOWER(?)
        ORDER BY id DESC
        LIMIT 1
        """,
        (str(customer_id), str(request_type).upper(),
         str(nominee_email))
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def has_any_pending_request(customer_id):
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT COUNT(*) FROM nominee_requests
        WHERE customer_id = ? AND status = 'PENDING'
        """,
        (str(customer_id),)
    )
    count = cur.fetchone()[0]
    conn.close()
    return count > 0


# ============================================================
# CREATE REQUEST
# ============================================================

def create_nominee_request(
    customer_id, user_id, request_type,
    nominee_name, nominee_email, relationship,
    percentage_share=None, partner_share=0, reason="",
    mobile_number="",
    date_of_birth="",
    residential_address="",
    govt_id_type="",
    govt_id_number="",
):
    """
    Create a pending nominee request.
    Returns (req_id, error). error is None on success.
    """
    request_type = str(request_type).upper()

    # ---- duplicate guard ----
    dup = find_pending_duplicate(
        customer_id, request_type, nominee_email
    )
    if dup:
        return None, (
            f"Request Already Sent — you already have a pending "
            f"#{request_type} request for {nominee_email} "
            f"(Request #{dup['id']}, submitted {dup['created_at']})."
        )

    # ---- ADD guards ----
    if request_type == "ADD":
        active = _active_nominees(customer_id)
        if len(active) >= MAX_NOMINEES:
            return None, (
                f"Maximum of {MAX_NOMINEES} nominees allowed. "
                f"Delete one first."
            )

        new_share = int(percentage_share or 0)
        partner = int(partner_share or 0)

        if len(active) == 0:
            if new_share != 100:
                return None, (
                    "The first nominee must be assigned 100% authority."
                )
            partner = 0
        else:
            if new_share <= 0 or new_share >= 100:
                return None, (
                    "New nominee share must be between 1 and 99."
                )
            if new_share + partner != 100:
                return None, (
                    "Total authority must equal exactly 100%."
                )

        percentage_share = new_share

    elif request_type == "DELETE":
        percentage_share = 0
        partner_share = 0

    # ---- Insert ----
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO nominee_requests
            (customer_id, user_id, request_type, nominee_name,
             nominee_email, relationship, percentage_share,
             partner_share, reason,
             mobile_number, date_of_birth, residential_address,
             govt_id_type, govt_id_number)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            customer_id, user_id, request_type, nominee_name,
            nominee_email, relationship,
            int(percentage_share or 0),
            int(partner_share or 0),
            reason,
            mobile_number or "",
            date_of_birth or "",
            residential_address or "",
            govt_id_type or "",
            govt_id_number or "",
        )
    )
    req_id = cur.lastrowid
    conn.commit()
    conn.close()
    return req_id, None


# ============================================================
# READ
# ============================================================

def get_pending_nominee_requests():
    conn = _get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM nominee_requests
        WHERE status = 'PENDING'
        ORDER BY created_at DESC
        """
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_nominee_requests_for_customer(customer_id, limit=50):
    conn = _get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM nominee_requests
        WHERE customer_id = ?
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (customer_id, limit)
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_all_nominee_requests(limit=200):
    conn = _get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM nominee_requests
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (limit,)
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


# ============================================================
# APPROVE / REJECT / CANCEL
# ============================================================

def approve_nominee_request(request_id, admin_id, note=""):
    conn = _get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute(
        "SELECT * FROM nominee_requests WHERE id = ? AND status = 'PENDING'",
        (request_id,)
    )
    row = cur.fetchone()

    if not row:
        conn.close()
        return False, "Request not found or already processed."

    req = dict(row)

    if req["request_type"] == "ADD":
        from database import get_nominees
        active_df = get_nominees(req["customer_id"])
        if not active_df.empty and len(active_df) >= MAX_NOMINEES:
            conn.close()
            return False, (
                f"Cannot approve: customer already has "
                f"{MAX_NOMINEES} active nominees."
            )

    cur.execute(
        """
        UPDATE nominee_requests
        SET status = 'APPROVED',
            decided_by = ?,
            decision_note = ?,
            decided_at = ?
        WHERE id = ?
        """,
        (admin_id, note, datetime.utcnow().isoformat(), request_id)
    )

    conn.commit()
    conn.close()

    # ---- Apply to main nominees table ----
    from database import (
        add_nominee,
        delete_nominee_by_email,
        get_nominees,
        set_nominee_share,
        VERIFICATION_PENDING,
    )

    if req["request_type"] == "ADD":
        new_share = int(req.get("percentage_share") or 0)
        partner_share = int(req.get("partner_share") or 0)

        if partner_share > 0:
            existing = get_nominees(req["customer_id"])
            if not existing.empty:
                first_row = existing.iloc[0]
                set_nominee_share(int(first_row["id"]), partner_share)

        existing_now = get_nominees(req["customer_id"])
        is_first = existing_now.empty
        default_alerts = 1 if is_first else 0

        add_nominee(
            customer_id=req["customer_id"],
            nominee_name=req["nominee_name"],
            nominee_email=req["nominee_email"],
            relationship=req["relationship"],
            percentage_share=new_share or None,
            alert_enabled=default_alerts,
            mobile_number=req.get("mobile_number", "") or "",
            date_of_birth=req.get("date_of_birth", "") or "",
            residential_address=(
                req.get("residential_address", "") or ""
            ),
            govt_id_type=req.get("govt_id_type", "") or "",
            govt_id_number=req.get("govt_id_number", "") or "",
            verification_status=VERIFICATION_PENDING,
        )

    elif req["request_type"] == "DELETE":
        delete_nominee_by_email(
            req["customer_id"], req["nominee_email"]
        )

    return True, (
        "Nominee request approved. Nominee is in PENDING "
        "verification and will not receive alerts until KYC "
        "is verified."
    )


def reject_nominee_request(request_id, admin_id, note=""):
    if not note or not note.strip():
        return False, "A rejection reason is required."

    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE nominee_requests
        SET status = 'REJECTED',
            decided_by = ?,
            decision_note = ?,
            decided_at = ?
        WHERE id = ? AND status = 'PENDING'
        """,
        (admin_id, note.strip(), datetime.utcnow().isoformat(), request_id)
    )

    if cur.rowcount == 0:
        conn.close()
        return False, "Request not found or already processed."

    conn.commit()
    conn.close()
    return True, "Nominee request rejected."


def cancel_nominee_request(request_id, customer_id):
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE nominee_requests
        SET status = 'CANCELLED',
            decided_at = ?
        WHERE id = ? AND customer_id = ? AND status = 'PENDING'
        """,
        (datetime.utcnow().isoformat(), request_id, customer_id)
    )

    if cur.rowcount == 0:
        conn.close()
        return False, "Request not found or already processed."

    conn.commit()
    conn.close()
    return True, "Request cancelled."


def get_approved_nominees(customer_id):
    from database import get_nominees
    df = get_nominees(customer_id)
    if df.empty:
        return []
    return df.to_dict("records")