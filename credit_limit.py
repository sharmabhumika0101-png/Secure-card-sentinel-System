# ============================================================
# CREDIT LIMIT MANAGEMENT
# All changes require admin approval — no auto-approval.
# ============================================================

import sqlite3
from datetime import datetime

CREDIT_LIMIT_DB = "credit_limits.db"

# Policy bounds
DEFAULT_CREDIT_LIMIT = 50000.0
MIN_CREDIT_LIMIT     = 10000.0
MAX_CREDIT_LIMIT     = 1000000.0
MIN_INCREASE_STEP    = 5000.0
MIN_DECREASE_STEP    = 5000.0

AUTO_APPROVE_SCORE = 75
REVIEW_SCORE       = 45


def initialize_credit_limit_db():
    conn = sqlite3.connect(CREDIT_LIMIT_DB, check_same_thread=False)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS credit_limits (
            customer_id TEXT PRIMARY KEY,
            current_limit REAL NOT NULL,
            updated_at TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS credit_limit_requests (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id       TEXT NOT NULL,
            user_id           TEXT NOT NULL,
            request_type      TEXT NOT NULL,
            current_limit     REAL NOT NULL,
            requested_limit   REAL NOT NULL,
            requested_delta   REAL NOT NULL,
            reason            TEXT,
            status            TEXT DEFAULT 'PENDING',
            eligibility_score REAL,
            eligibility_note  TEXT,
            decided_by        TEXT,
            decision_note     TEXT,
            created_at        TEXT DEFAULT CURRENT_TIMESTAMP,
            decided_at        TEXT
        )
    """)

    conn.commit()
    conn.close()


def get_current_limit(customer_id):
    customer_id = str(customer_id).strip()
    conn = sqlite3.connect(CREDIT_LIMIT_DB, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(
        "SELECT current_limit FROM credit_limits WHERE customer_id = ?",
        (customer_id,)
    )
    row = cur.fetchone()
    if row is None:
        cur.execute(
            "INSERT INTO credit_limits (customer_id, current_limit, updated_at) VALUES (?, ?, ?)",
            (customer_id, DEFAULT_CREDIT_LIMIT, datetime.utcnow().isoformat())
        )
        conn.commit()
        conn.close()
        return DEFAULT_CREDIT_LIMIT
    conn.close()
    return float(row[0])


def set_current_limit(customer_id, new_limit):
    """ONLY called by approve_request(). Never called from create_request()."""
    customer_id = str(customer_id).strip()
    new_limit = float(new_limit)
    conn = sqlite3.connect(CREDIT_LIMIT_DB, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO credit_limits (customer_id, current_limit, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(customer_id) DO UPDATE
        SET current_limit = excluded.current_limit,
            updated_at    = excluded.updated_at
        """,
        (customer_id, new_limit, datetime.utcnow().isoformat())
    )
    conn.commit()
    conn.close()


def evaluate_eligibility(customer_id, request_type, requested_limit,
                          stats=None, profile=None):
    """Informational only — never auto-approves."""
    stats = stats or {}
    profile = profile or {}
    current_limit = get_current_limit(customer_id)
    requested_limit = float(requested_limit)

    total = int(stats.get("total", 0))
    fraud = int(stats.get("fraud", 0))
    avg_amount = float(profile.get("avg_amount", 0) or 0)

    checks = []

    in_bounds = MIN_CREDIT_LIMIT <= requested_limit <= MAX_CREDIT_LIMIT
    checks.append({
        "name": "Within policy bounds", "passed": in_bounds,
        "detail": f"₹{MIN_CREDIT_LIMIT:,.0f} – ₹{MAX_CREDIT_LIMIT:,.0f}",
    })

    delta = requested_limit - current_limit
    if request_type == "INCREASE":
        step_ok = abs(delta) >= MIN_INCREASE_STEP
        step_detail = f"Min increase ₹{MIN_INCREASE_STEP:,.0f}"
    else:
        step_ok = abs(delta) >= MIN_DECREASE_STEP
        step_detail = f"Min decrease ₹{MIN_DECREASE_STEP:,.0f}"
    checks.append({
        "name": "Minimum change amount", "passed": step_ok, "detail": step_detail,
    })

    history_ok = total >= 10
    checks.append({
        "name": "Transaction history", "passed": history_ok,
        "detail": f"{total} transactions (min 10)",
    })

    fraud_rate = (fraud / total * 100) if total > 0 else 0.0
    fraud_ok = fraud_rate <= 15.0
    checks.append({
        "name": "Fraud rate", "passed": fraud_ok,
        "detail": f"{fraud_rate:.1f}% (max 15%)",
    })

    if request_type == "INCREASE":
        utilization = (avg_amount / current_limit * 100) if current_limit > 0 else 0
        util_ok = utilization <= 70.0
        checks.append({
            "name": "Current utilization", "passed": util_ok,
            "detail": f"{utilization:.1f}% (max 70%)",
        })

    passed_count = sum(1 for c in checks if c["passed"])
    score = int(round(passed_count / len(checks) * 100)) if checks else 0

    if score >= AUTO_APPROVE_SCORE:
        rec = "APPROVE"
    elif score >= REVIEW_SCORE:
        rec = "REVIEW"
    else:
        rec = "REJECT"

    if avg_amount > 0:
        max_allowed = min(max(avg_amount * 10, current_limit), MAX_CREDIT_LIMIT)
    else:
        max_allowed = min(current_limit * 2, MAX_CREDIT_LIMIT)

    return {
        "score": score, "recommendation": rec, "checks": checks,
        "max_allowed": float(max_allowed), "fraud_rate": fraud_rate,
    }


def create_request(customer_id, user_id, request_type,
                   requested_limit, reason, eligibility):
    """
    Insert a PENDING request. NEVER updates the limit.
    Approval (and limit update) only happens in approve_request().
    """
    customer_id = str(customer_id).strip()
    requested_limit = float(requested_limit)
    current_limit = get_current_limit(customer_id)
    requested_delta = requested_limit - current_limit

    conn = sqlite3.connect(CREDIT_LIMIT_DB, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO credit_limit_requests
            (customer_id, user_id, request_type,
             current_limit, requested_limit, requested_delta,
             reason, status, eligibility_score, eligibility_note, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?, ?)
        """,
        (customer_id, str(user_id), request_type,
         current_limit, requested_limit, requested_delta,
         reason or "", eligibility.get("score"),
         eligibility.get("recommendation"), datetime.utcnow().isoformat())
    )
    request_id = cur.lastrowid
    conn.commit()
    conn.close()
    # 🔒 No set_current_limit() call here — admin approval only.
    return request_id


def get_requests_for_customer(customer_id, limit=100):
    conn = sqlite3.connect(CREDIT_LIMIT_DB, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM credit_limit_requests WHERE customer_id = ? "
        "ORDER BY created_at DESC LIMIT ?",
        (str(customer_id), int(limit))
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_pending_requests():
    conn = sqlite3.connect(CREDIT_LIMIT_DB, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM credit_limit_requests WHERE status = 'PENDING' "
        "ORDER BY created_at DESC"
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_all_requests(limit=200):
    conn = sqlite3.connect(CREDIT_LIMIT_DB, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM credit_limit_requests ORDER BY created_at DESC LIMIT ?",
        (int(limit),)
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def approve_request(request_id, admin_id, note=""):
    """Approve AND apply the new credit limit."""
    conn = sqlite3.connect(CREDIT_LIMIT_DB, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute(
        "SELECT * FROM credit_limit_requests WHERE id = ? AND status = 'PENDING'",
        (int(request_id),)
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return False, "Request not found or already processed."

    req = dict(row)

    cur.execute(
        "UPDATE credit_limit_requests SET status = 'APPROVED', "
        "decided_by = ?, decision_note = ?, decided_at = ? WHERE id = ?",
        (str(admin_id), note or "", datetime.utcnow().isoformat(),
         int(request_id))
    )
    conn.commit()
    conn.close()

    set_current_limit(req["customer_id"], float(req["requested_limit"]))

    return True, (
        f"Request #{request_id} approved. "
        f"New limit: ₹{float(req['requested_limit']):,.0f}"
    )


def reject_request(request_id, admin_id, note=""):
    conn = sqlite3.connect(CREDIT_LIMIT_DB, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(
        "UPDATE credit_limit_requests SET status = 'REJECTED', "
        "decided_by = ?, decision_note = ?, decided_at = ? "
        "WHERE id = ? AND status = 'PENDING'",
        (str(admin_id), note or "", datetime.utcnow().isoformat(),
         int(request_id))
    )
    if cur.rowcount == 0:
        conn.close()
        return False, "Request not found or already processed."
    conn.commit()
    conn.close()
    return True, f"Request #{request_id} rejected."


def cancel_request(request_id, customer_id):
    conn = sqlite3.connect(CREDIT_LIMIT_DB, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(
        "UPDATE credit_limit_requests SET status = 'CANCELLED', "
        "decided_at = ? WHERE id = ? AND customer_id = ? AND status = 'PENDING'",
        (datetime.utcnow().isoformat(), int(request_id), str(customer_id))
    )
    if cur.rowcount == 0:
        conn.close()
        return False, "Request not found or already processed."
    conn.commit()
    conn.close()
    return True, f"Request #{request_id} cancelled."