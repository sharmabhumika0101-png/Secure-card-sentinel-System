# ============================================================
# DATABASE  (transactions, nominees, alerts, customer merchants,
#           nominee verification, transaction request workflow)
# ============================================================

import sqlite3
import uuid
import pandas as pd

from datetime import datetime, date

from config import DATABASE_FILE


def get_connection():
    return sqlite3.connect(
        DATABASE_FILE,
        check_same_thread=False
    )


# ============================================================
# ALERT CATEGORY CONSTANTS
# ============================================================

ALERT_CATEGORIES = {
    "fraud":          "🚨 Fraud Transaction Alerts",
    "review":         "⚠️ Review Required",
    "history":        "📜 Transaction History Alerts",
    "card_control":   "🎛️ Card Control Events",
    "nominee_change": "👥 Nominee Change Alerts",
    "credit_limit":   "💠 Credit Limit Alerts",
    "login":          "🔐 Login / Security Alerts",
}

DEFAULT_ALERT_PREFS = {
    "fraud":          True,
    "review":         False,
    "history":        False,
    "card_control":   False,
    "nominee_change": True,
    "credit_limit":   True,
    "login":          False,
}

# Verification states for a nominee
VERIFICATION_PENDING  = "PENDING"
VERIFICATION_VERIFIED = "VERIFIED"
VERIFICATION_REJECTED = "REJECTED"

GOVT_ID_TYPES = [
    "Aadhaar",
    "PAN",
    "Passport",
    "Driving License",
    "Voter ID",
    "Other",
]

# Transaction request types handled by the new workflow
TXN_REQUEST_TYPES = [
    "DISPUTE_TRANSACTION",
    "REFUND_REQUEST",
    "CHARGEBACK",
    "CLARIFICATION",
    "OTHER",
]


# ============================================================
# INITIALIZE
# ============================================================

def initialize_database():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id TEXT,
            customer_id TEXT,
            name TEXT,
            card_last4 TEXT,
            phone TEXT,
            transaction_time TEXT,
            amount REAL,
            location TEXT,
            transaction_type TEXT,
            is_fraud INTEGER,
            rule_score REAL,
            ml_probability REAL,
            combined_score REAL,
            final_status TEXT,
            amount_ratio REAL,
            max_amount_ratio REAL,
            high_amount INTEGER,
            very_high_amount INTEGER,
            location_mismatch INTEGER,
            unusual_hour INTEGER,
            velocity_count INTEGER,
            rapid_transaction INTEGER,
            alert_sent INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS nominees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id TEXT NOT NULL,
            nominee_name TEXT NOT NULL,
            nominee_email TEXT NOT NULL,
            relationship TEXT,
            percentage_share INTEGER DEFAULT 0,
            alert_enabled INTEGER DEFAULT 1,
            verified INTEGER DEFAULT 0,
            alert_via_email INTEGER DEFAULT 1,
            -- NEW: full KYC fields
            mobile_number TEXT,
            date_of_birth TEXT,
            residential_address TEXT,
            govt_id_type TEXT,
            govt_id_number TEXT,
            verification_status TEXT DEFAULT 'PENDING',
            verified_by TEXT,
            verified_at TEXT,
            verification_note TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    # ---- migrate existing nominees table ----
    cursor.execute("PRAGMA table_info(nominees)")
    nominee_cols = {row[1] for row in cursor.fetchall()}

    def _add_col(name, ddl):
        if name not in nominee_cols:
            try:
                cursor.execute(f"ALTER TABLE nominees ADD COLUMN {ddl}")
            except sqlite3.OperationalError:
                pass

    _add_col("percentage_share",
             "percentage_share INTEGER DEFAULT 0")
    _add_col("alert_enabled",
             "alert_enabled INTEGER DEFAULT 1")
    _add_col("mobile_number",
             "mobile_number TEXT")
    _add_col("date_of_birth",
             "date_of_birth TEXT")
    _add_col("residential_address",
             "residential_address TEXT")
    _add_col("govt_id_type",
             "govt_id_type TEXT")
    _add_col("govt_id_number",
             "govt_id_number TEXT")
    _add_col("verification_status",
             "verification_status TEXT DEFAULT 'PENDING'")
    _add_col("verified_by",
             "verified_by TEXT")
    _add_col("verified_at",
             "verified_at TEXT")
    _add_col("verification_note",
             "verification_note TEXT")

    # ---- alerts table ----
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id TEXT,
            recipient_email TEXT,
            recipient_type TEXT,
            nominee_id INTEGER,
            alert_type TEXT,
            status TEXT,
            message TEXT,
            reason TEXT,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cursor.execute("PRAGMA table_info(alerts)")
    alert_cols = {row[1] for row in cursor.fetchall()}
    if "reason" not in alert_cols:
        try:
            cursor.execute("ALTER TABLE alerts ADD COLUMN reason TEXT")
        except sqlite3.OperationalError:
            pass

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS customer_merchants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id TEXT NOT NULL,
            merchant_name TEXT NOT NULL,
            flag TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(customer_id, merchant_name)
        )
        """
    )

    # ---- master alert toggle audit log ----
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS nominee_alert_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nominee_id INTEGER NOT NULL,
            customer_id TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            actor_role TEXT NOT NULL,
            new_state INTEGER NOT NULL,
            note TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    # ---- per-category alert preferences ----
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS nominee_alert_preferences (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            nominee_id      INTEGER NOT NULL,
            alert_category  TEXT NOT NULL,
            enabled         INTEGER NOT NULL DEFAULT 0,
            updated_by      TEXT,
            updated_role    TEXT,
            updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(nominee_id, alert_category)
        )
        """
    )

    # ---- per-category preference audit log ----
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS nominee_alert_category_events (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            nominee_id      INTEGER NOT NULL,
            customer_id     TEXT NOT NULL,
            alert_category  TEXT NOT NULL,
            new_state       INTEGER NOT NULL,
            actor_id        TEXT NOT NULL,
            actor_role      TEXT NOT NULL,
            note            TEXT,
            created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    # ---- NEW: transaction request workflow ----
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS transaction_requests (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id       TEXT NOT NULL UNIQUE,
            customer_id      TEXT NOT NULL,
            user_id          TEXT NOT NULL,
            transaction_id   TEXT,
            request_type     TEXT NOT NULL,
            subject          TEXT,
            description      TEXT,
            reference_amount REAL,
            status           TEXT DEFAULT 'PENDING',
            decided_by       TEXT,
            decision_note    TEXT,
            created_at       TEXT DEFAULT CURRENT_TIMESTAMP,
            decided_at       TEXT
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS transaction_request_events (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id    TEXT NOT NULL,
            customer_id   TEXT NOT NULL,
            event_type    TEXT NOT NULL,
            actor_id      TEXT,
            actor_role    TEXT,
            note          TEXT,
            created_at    TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    connection.commit()
    connection.close()


# ============================================================
# TRANSACTIONS
# ============================================================

def _resolve_transaction_time(transaction):
    """
    Return the value to store in the transactions.transaction_time
    column.

    Priority:
      1. initiated_at          — real IST wall-clock time captured
                                 by stamp_transaction_now_ist() in
                                 app.py at the moment the transaction
                                 was initiated. This is what the
                                 Live Monitor and Manual Test both
                                 set, and it is what we want the
                                 audit log to reflect.
      2. transaction_time_ist  — same value with tz label appended.
      3. transaction_time      — fallback. NOTE: in the Manual Test
                                 flow this is the *simulated* hour
                                 Timestamp used by the rule engine,
                                 so it should only be used if
                                 initiated_at is missing.
      4. ""                    — last-resort empty string.

    Historical rows are NEVER affected by this logic — it only
    decides what value is written for a brand-new INSERT.
    """
    for key in ("initiated_at", "transaction_time_ist"):
        value = transaction.get(key)
        if value not in (None, "", "—"):
            return str(value)

    value = transaction.get("transaction_time")
    if value is not None:
        return str(value)

    return ""


def save_transaction(transaction, rule_result, ml_result,
                     combined_score, final_status, alert_sent=False):

    connection = get_connection()
    cursor = connection.cursor()

    # CHANGED: persist the real initiation time (IST) rather than the
    # raw transaction_time, which the rule engine may treat as the
    # simulated hour in the Manual Test flow.
    tx_time = _resolve_transaction_time(transaction)

    cursor.execute(
        """
        INSERT INTO transactions (
            transaction_id, customer_id, name, card_last4, phone,
            transaction_time, amount, location, transaction_type,
            is_fraud, rule_score, ml_probability, combined_score,
            final_status, amount_ratio, max_amount_ratio,
            high_amount, very_high_amount, location_mismatch,
            unusual_hour, velocity_count, rapid_transaction,
            alert_sent
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(transaction.get("transaction_id", "")).strip(),
            transaction.get("customer_id"),
            transaction.get("name"),
            transaction.get("card_last4"),
            transaction.get("phone"),
            tx_time,
            float(transaction.get("amount", 0)),
            transaction.get("location"),
            transaction.get("transaction_type"),
            int(transaction.get("is_fraud", 0)),
            float(rule_result["rule_score"]),
            float(ml_result["ml_probability"]),
            float(combined_score),
            final_status,
            float(rule_result["amount_ratio"]),
            float(rule_result["max_amount_ratio"]),
            int(rule_result["high_amount"]),
            int(rule_result["very_high_amount"]),
            int(rule_result["location_mismatch"]),
            int(rule_result["unusual_hour"]),
            int(rule_result["velocity_count"]),
            int(rule_result["rapid_transaction"]),
            int(alert_sent)
        )
    )

    connection.commit()
    connection.close()


def get_recent_transactions(limit=50, customer_id=None):

    connection = get_connection()

    if customer_id is not None:
        df = pd.read_sql_query(
            """
            SELECT * FROM transactions
            WHERE customer_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            connection,
            params=(str(customer_id), int(limit))
        )
    else:
        df = pd.read_sql_query(
            """
            SELECT * FROM transactions
            ORDER BY id DESC
            LIMIT ?
            """,
            connection,
            params=(int(limit),)
        )

    connection.close()
    return df


def get_transaction_by_id(transaction_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()
    cursor.execute(
        "SELECT * FROM transactions WHERE transaction_id = ?",
        (str(transaction_id).strip(),)
    )
    row = cursor.fetchone()
    connection.close()
    return dict(row) if row else None


def get_filtered_transactions(
    customer_id=None,
    start_date=None,
    end_date=None,
    min_amount=None,
    max_amount=None,
    status=None,
    search=None,
    limit=1000
):

    connection = get_connection()

    query = "SELECT * FROM transactions WHERE 1=1"
    params = []

    if customer_id is not None:
        query += " AND customer_id = ?"
        params.append(str(customer_id))

    if start_date:
        query += " AND date(transaction_time) >= date(?)"
        params.append(start_date)

    if end_date:
        query += " AND date(transaction_time) <= date(?)"
        params.append(end_date)

    if min_amount is not None:
        query += " AND amount >= ?"
        params.append(float(min_amount))

    if max_amount is not None:
        query += " AND amount <= ?"
        params.append(float(max_amount))

    if status:
        query += " AND final_status = ?"
        params.append(str(status))

    if search:
        query += (
            " AND (transaction_id LIKE ? OR location LIKE ? "
            "OR customer_id LIKE ?)"
        )
        like = f"%{search}%"
        params.extend([like, like, like])

    query += " ORDER BY id DESC LIMIT ?"
    params.append(int(limit))

    df = pd.read_sql_query(query, connection, params=tuple(params))
    connection.close()
    return df


# ============================================================
# NEW: DATE-SCOPED ("TODAY") QUERIES
# ============================================================

def _resolve_day(day=None):
    """
    Normalise a 'day' argument to an ISO date string (YYYY-MM-DD).
    Accepts: None (=> today, local time), a date/datetime object,
    or a string already in YYYY-MM-DD form.
    """
    if day is None:
        return date.today().isoformat()
    if isinstance(day, (datetime, date)):
        return day.date().isoformat() if isinstance(day, datetime) \
            else day.isoformat()
    return str(day)[:10]


def get_transactions_for_day(day=None, customer_id=None, limit=5000):
    """
    All transactions whose transaction_time falls on `day`
    (default: today, local time). Returns a DataFrame.
    """
    day_str = _resolve_day(day)

    connection = get_connection()

    query = (
        "SELECT * FROM transactions "
        "WHERE date(transaction_time) = date(?)"
    )
    params = [day_str]

    if customer_id is not None:
        query += " AND customer_id = ?"
        params.append(str(customer_id))

    query += " ORDER BY id DESC LIMIT ?"
    params.append(int(limit))

    df = pd.read_sql_query(query, connection, params=tuple(params))
    connection.close()
    return df


def get_suspicious_transactions_for_day(day=None, customer_id=None, limit=5000):
    """
    Rows for `day` that are fraud OR labelled fraud OR alerted OR
    have a combined_score at/above the review threshold.
    """
    day_str = _resolve_day(day)

    connection = get_connection()

    query = """
        SELECT transaction_id, customer_id, name, card_last4,
               transaction_time, amount, location, transaction_type,
               is_fraud, rule_score, ml_probability, combined_score,
               final_status, high_amount, very_high_amount,
               location_mismatch, unusual_hour, rapid_transaction,
               alert_sent
        FROM transactions
        WHERE date(transaction_time) = date(?)
          AND (
                final_status = 'FRAUD'
             OR is_fraud = 1
             OR alert_sent = 1
             OR combined_score >= 0.5
          )
    """
    params = [day_str]

    if customer_id is not None:
        query += " AND customer_id = ?"
        params.append(str(customer_id))

    query += " ORDER BY combined_score DESC, id DESC LIMIT ?"
    params.append(int(limit))

    df = pd.read_sql_query(query, connection, params=tuple(params))
    connection.close()
    return df


def get_daily_statistics(day=None, customer_id=None):
    """
    Reconciled per-day statistics.

    Unlike get_statistics(), every transaction on `day` lands in
    exactly one bucket, so:

        total == fraud + legitimate + review + other

    Buckets:
        fraud       : final_status = 'FRAUD'
        legitimate  : final_status = 'LEGITIMATE'
        review      : final_status in ('REVIEW', 'SUSPICIOUS', ...)
        other       : any other / NULL final_status
    """
    day_str = _resolve_day(day)

    connection = get_connection()
    cursor = connection.cursor()

    base = "FROM transactions WHERE date(transaction_time) = date(?)"
    params = [day_str]

    if customer_id is not None:
        base += " AND customer_id = ?"
        params.append(str(customer_id))

    cursor.execute(f"SELECT COUNT(*) {base}", tuple(params))
    total = cursor.fetchone()[0]

    cursor.execute(
        f"SELECT COUNT(*) {base} AND final_status = 'FRAUD'",
        tuple(params)
    )
    fraud = cursor.fetchone()[0]

    cursor.execute(
        f"SELECT COUNT(*) {base} AND final_status = 'LEGITIMATE'",
        tuple(params)
    )
    legitimate = cursor.fetchone()[0]

    cursor.execute(
        f"SELECT COUNT(*) {base} AND final_status IN "
        f"('REVIEW', 'SUSPICIOUS', 'PENDING')",
        tuple(params)
    )
    review = cursor.fetchone()[0]

    other = total - fraud - legitimate - review

    cursor.execute(
        f"SELECT COUNT(*) {base} AND alert_sent = 1",
        tuple(params)
    )
    alerts = cursor.fetchone()[0]

    cursor.execute(
        f"SELECT COUNT(*) {base} AND is_fraud = 1",
        tuple(params)
    )
    is_fraud_label = cursor.fetchone()[0]

    connection.close()

    return {
        "day": day_str,
        "total": total,
        "fraud": fraud,
        "legitimate": legitimate,
        "review": review,
        "other": other,
        "alerts": alerts,
        "is_fraud_label": is_fraud_label,
        # sanity check — should always be True
        "reconciled": (fraud + legitimate + review + other) == total,
    }


# ============================================================
# STATISTICS  (all-time, kept for backwards compatibility)
# ============================================================

def get_statistics(customer_id=None):
    """
    All-time statistics.

    CHANGED: now also returns 'review' and 'other' so the caller can
    reconcile total == fraud + legitimate + review + other.
    """
    connection = get_connection()
    cursor = connection.cursor()

    where = ""
    params = ()
    if customer_id is not None:
        where = " WHERE customer_id = ?"
        params = (str(customer_id),)

    cursor.execute(f"SELECT COUNT(*) FROM transactions{where}", params)
    total = cursor.fetchone()[0]

    cursor.execute(
        f"SELECT COUNT(*) FROM transactions{where}"
        f"{' AND' if where else ' WHERE'} final_status = 'FRAUD'",
        params
    )
    fraud = cursor.fetchone()[0]

    cursor.execute(
        f"SELECT COUNT(*) FROM transactions{where}"
        f"{' AND' if where else ' WHERE'} final_status = 'LEGITIMATE'",
        params
    )
    legitimate = cursor.fetchone()[0]

    cursor.execute(
        f"SELECT COUNT(*) FROM transactions{where}"
        f"{' AND' if where else ' WHERE'} "
        f"final_status IN ('REVIEW', 'SUSPICIOUS', 'PENDING')",
        params
    )
    review = cursor.fetchone()[0]

    other = total - fraud - legitimate - review

    cursor.execute(
        f"SELECT COUNT(*) FROM transactions{where}"
        f"{' AND' if where else ' WHERE'} alert_sent = 1",
        params
    )
    alerts = cursor.fetchone()[0]

    connection.close()

    return {
        "total": total,
        "fraud": fraud,
        "legitimate": legitimate,
        "review": review,
        "other": other,
        "alerts": alerts,
        "reconciled": (fraud + legitimate + review + other) == total,
    }


# ============================================================
# AUTHORITY VALIDATION HELPERS
# ============================================================

def validate_authority_split(shares):
    """
    Validate a list of integer percentages.
    """
    try:
        vals = [int(s) for s in shares]
    except Exception:
        return False, "Shares must be integers."

    if not vals:
        return False, "At least one nominee is required."
    if len(vals) > 2:
        return False, "Maximum of 2 nominees allowed."
    for v in vals:
        if v <= 0 or v > 100:
            return False, "Each share must be between 1 and 100."
    if sum(vals) != 100:
        return False, "Total authority must equal exactly 100%."

    return True, ""


# ============================================================
# NOMINEES  (with full KYC)
# ============================================================

def _count_nominees(cursor, customer_id):
    cursor.execute(
        "SELECT COUNT(*) FROM nominees WHERE customer_id = ?",
        (str(customer_id),)
    )
    return cursor.fetchone()[0]


def _seed_default_alert_prefs(cursor, nominee_id, is_first):
    defaults = dict(DEFAULT_ALERT_PREFS)
    if not is_first:
        defaults["review"] = False
        defaults["card_control"] = False

    for cat, val in defaults.items():
        cursor.execute(
            """
            INSERT OR IGNORE INTO nominee_alert_preferences
            (nominee_id, alert_category, enabled, updated_by, updated_role)
            VALUES (?, ?, ?, 'system', 'system')
            """,
            (int(nominee_id), cat, 1 if val else 0)
        )


def add_nominee(
    customer_id,
    nominee_name,
    nominee_email,
    relationship,
    percentage_share=None,
    alert_enabled=None,
    mobile_number="",
    date_of_birth="",
    residential_address="",
    govt_id_type="",
    govt_id_number="",
    verification_status=VERIFICATION_PENDING,
):
    """
    Add a nominee.

    Rules:
      - Max 2 nominees per customer.
      - First nominee alerts ON by default.
      - Second nominee alerts OFF by default.
      - New nominees start in PENDING verification state.
      - Alerts are only sent once verification_status == VERIFIED.
    """
    connection = get_connection()
    cursor = connection.cursor()

    existing = _count_nominees(cursor, customer_id)
    if existing >= 2:
        connection.close()
        raise ValueError(
            "Maximum of 2 nominees allowed. Delete one before adding."
        )

    if existing == 0:
        default_share = 100
        default_alerts = 1
    else:
        default_share = 0
        default_alerts = 0

    if percentage_share is None:
        percentage_share = default_share
    if alert_enabled is None:
        alert_enabled = default_alerts

    cursor.execute(
        """
        INSERT INTO nominees
        (customer_id, nominee_name, nominee_email, relationship,
         percentage_share, alert_enabled,
         mobile_number, date_of_birth, residential_address,
         govt_id_type, govt_id_number, verification_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            customer_id, nominee_name, nominee_email, relationship,
            int(percentage_share), int(alert_enabled),
            mobile_number or "",
            date_of_birth or "",
            residential_address or "",
            govt_id_type or "",
            govt_id_number or "",
            verification_status or VERIFICATION_PENDING,
        )
    )

    nominee_id = cursor.lastrowid

    _seed_default_alert_prefs(cursor, nominee_id, is_first=(existing == 0))

    connection.commit()
    connection.close()
    return nominee_id


def set_nominee_share(nominee_id, new_share):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "UPDATE nominees SET percentage_share = ? WHERE id = ?",
        (int(new_share), int(nominee_id))
    )
    connection.commit()
    connection.close()


def set_nominee_verification(
    nominee_id,
    status,
    admin_id="",
    note="",
):
    """
    Update the KYC verification status for a nominee.
    Only VERIFIED nominees receive alerts.
    """
    status = str(status).upper()
    if status not in (
        VERIFICATION_PENDING,
        VERIFICATION_VERIFIED,
        VERIFICATION_REJECTED,
    ):
        return False, f"Invalid verification status: {status}"

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT id FROM nominees WHERE id = ?", (int(nominee_id),)
    )
    if cursor.fetchone() is None:
        connection.close()
        return False, "Nominee not found."

    cursor.execute(
        """
        UPDATE nominees
        SET verification_status = ?,
            verified_by = ?,
            verified_at = ?,
            verification_note = ?
        WHERE id = ?
        """,
        (
            status,
            str(admin_id or ""),
            datetime.utcnow().isoformat(),
            note or "",
            int(nominee_id),
        )
    )

    connection.commit()
    connection.close()

    return True, f"Nominee #{nominee_id} verification set to {status}."


def get_nominees(customer_id):

    connection = get_connection()

    df = pd.read_sql_query(
        """
        SELECT * FROM nominees
        WHERE customer_id = ?
        ORDER BY percentage_share DESC, id ASC
        """,
        connection,
        params=(str(customer_id),)
    )

    connection.close()
    return df


def get_all_nominees():
    connection = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM nominees ORDER BY customer_id, percentage_share DESC",
        connection
    )
    connection.close()
    return df


def get_pending_verification_nominees():
    """All nominees whose KYC is still PENDING."""
    connection = get_connection()
    df = pd.read_sql_query(
        """
        SELECT * FROM nominees
        WHERE verification_status = 'PENDING'
        ORDER BY created_at ASC
        """,
        connection
    )
    connection.close()
    return df


def delete_nominee(nominee_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "DELETE FROM nominee_alert_preferences WHERE nominee_id = ?",
        (int(nominee_id),)
    )
    cursor.execute(
        "DELETE FROM nominee_alert_category_events WHERE nominee_id = ?",
        (int(nominee_id),)
    )
    cursor.execute(
        "DELETE FROM nominees WHERE id = ?",
        (int(nominee_id),)
    )

    connection.commit()
    connection.close()


def delete_nominee_by_email(customer_id, nominee_email):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT id FROM nominees "
        "WHERE customer_id = ? AND LOWER(nominee_email) = LOWER(?)",
        (str(customer_id), str(nominee_email))
    )
    row = cursor.fetchone()
    connection.commit()
    connection.close()

    if row:
        delete_nominee(int(row[0]))
        return True
    return False


def get_nominee_by_id(nominee_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM nominees WHERE id = ?", (int(nominee_id),))
    row = cursor.fetchone()
    connection.close()
    return dict(row) if row else None


def set_nominee_alert_enabled(nominee_id, enabled,
                              actor_id, actor_role,
                              note=""):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT * FROM nominees WHERE id = ?", (int(nominee_id),)
    )
    row = cursor.fetchone()
    if not row:
        connection.close()
        return False, "Nominee not found."

    cursor.execute(
        "UPDATE nominees SET alert_enabled = ? WHERE id = ?",
        (1 if enabled else 0, int(nominee_id))
    )

    cursor.execute(
        "SELECT customer_id FROM nominees WHERE id = ?",
        (int(nominee_id),)
    )
    customer_id = cursor.fetchone()[0]

    cursor.execute(
        """
        INSERT INTO nominee_alert_events
        (nominee_id, customer_id, actor_id, actor_role, new_state, note)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            int(nominee_id), customer_id,
            str(actor_id), str(actor_role),
            1 if enabled else 0, note or ""
        )
    )

    connection.commit()
    connection.close()

    state = "enabled" if enabled else "disabled"
    return True, f"Alert access {state} for nominee #{nominee_id}."


def get_nominee_alert_events(customer_id=None, nominee_id=None, limit=100):
    connection = get_connection()

    if nominee_id is not None:
        df = pd.read_sql_query(
            "SELECT * FROM nominee_alert_events "
            "WHERE nominee_id = ? ORDER BY id DESC LIMIT ?",
            connection,
            params=(int(nominee_id), int(limit))
        )
    elif customer_id is not None:
        df = pd.read_sql_query(
            "SELECT * FROM nominee_alert_events "
            "WHERE customer_id = ? ORDER BY id DESC LIMIT ?",
            connection,
            params=(str(customer_id), int(limit))
        )
    else:
        df = pd.read_sql_query(
            "SELECT * FROM nominee_alert_events ORDER BY id DESC LIMIT ?",
            connection,
            params=(int(limit),)
        )

    connection.close()
    return df


# ============================================================
# PER-CATEGORY ALERT PREFERENCES
# ============================================================

def get_nominee_alert_preferences(nominee_id):
    result = {code: False for code in ALERT_CATEGORIES.keys()}

    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        """
        SELECT alert_category, enabled FROM nominee_alert_preferences
        WHERE nominee_id = ?
        """,
        (int(nominee_id),)
    )
    for cat, enabled in cursor.fetchall():
        if cat in result:
            result[cat] = bool(enabled)
    connection.close()
    return result


def set_nominee_alert_category(nominee_id, alert_category,
                               enabled, actor_id, actor_role,
                               note=""):
    if alert_category not in ALERT_CATEGORIES:
        return False, f"Unknown alert category: {alert_category}"

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT customer_id FROM nominees WHERE id = ?",
        (int(nominee_id),)
    )
    row = cursor.fetchone()
    if not row:
        connection.close()
        return False, "Nominee not found."

    customer_id = row[0]

    cursor.execute(
        """
        INSERT INTO nominee_alert_preferences
        (nominee_id, alert_category, enabled, updated_by, updated_role,
         updated_at)
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(nominee_id, alert_category)
        DO UPDATE SET
            enabled = excluded.enabled,
            updated_by = excluded.updated_by,
            updated_role = excluded.updated_role,
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            int(nominee_id), alert_category,
            1 if enabled else 0,
            str(actor_id), str(actor_role)
        )
    )

    cursor.execute(
        """
        INSERT INTO nominee_alert_category_events
        (nominee_id, customer_id, alert_category, new_state,
         actor_id, actor_role, note)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            int(nominee_id), customer_id, alert_category,
            1 if enabled else 0,
            str(actor_id), str(actor_role), note or ""
        )
    )

    connection.commit()
    connection.close()

    state = "enabled" if enabled else "disabled"
    label = ALERT_CATEGORIES[alert_category]
    return True, f"{label} {state} for nominee #{nominee_id}."


def get_nominee_alert_category_events(
    customer_id=None, nominee_id=None, limit=100
):
    connection = get_connection()

    if nominee_id is not None:
        df = pd.read_sql_query(
            "SELECT * FROM nominee_alert_category_events "
            "WHERE nominee_id = ? ORDER BY id DESC LIMIT ?",
            connection,
            params=(int(nominee_id), int(limit))
        )
    elif customer_id is not None:
        df = pd.read_sql_query(
            "SELECT * FROM nominee_alert_category_events "
            "WHERE customer_id = ? ORDER BY id DESC LIMIT ?",
            connection,
            params=(str(customer_id), int(limit))
        )
    else:
        df = pd.read_sql_query(
            "SELECT * FROM nominee_alert_category_events "
            "ORDER BY id DESC LIMIT ?",
            connection,
            params=(int(limit),)
        )

    connection.close()
    return df


def get_nominees_with_preferences(customer_id):
    df = get_nominees(customer_id)
    if df.empty:
        return []
    nominees = df.to_dict("records")
    for n in nominees:
        n["preferences"] = get_nominee_alert_preferences(int(n["id"]))
    return nominees


# ============================================================
# ALERTS
# ============================================================

def log_alert(transaction_id, recipient_email, recipient_type,
              alert_type, status, message,
              reason=None, nominee_id=None):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO alerts
        (transaction_id, recipient_email, recipient_type,
         nominee_id, alert_type, status, message, reason)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(transaction_id).strip(),
            recipient_email,
            recipient_type,
            nominee_id,
            alert_type,
            status,
            message,
            reason
        )
    )

    connection.commit()
    connection.close()


def get_alerts_for_customer(customer_id, limit=100):

    connection = get_connection()

    df = pd.read_sql_query(
        """
        SELECT a.*
        FROM alerts a
        JOIN transactions t ON a.transaction_id = t.transaction_id
        WHERE t.customer_id = ?
        ORDER BY a.id DESC
        LIMIT ?
        """,
        connection,
        params=(str(customer_id), int(limit))
    )

    connection.close()
    return df


def get_recent_alerts(limit=50):

    connection = get_connection()

    df = pd.read_sql_query(
        "SELECT * FROM alerts ORDER BY id DESC LIMIT ?",
        connection,
        params=(limit,)
    )

    connection.close()
    return df


# NEW: alerts raised on a given day (default: today)
def get_alerts_for_day(day=None, limit=1000):
    day_str = _resolve_day(day)
    connection = get_connection()
    df = pd.read_sql_query(
        """
        SELECT * FROM alerts
        WHERE date(sent_at) = date(?)
        ORDER BY id DESC
        LIMIT ?
        """,
        connection,
        params=(day_str, int(limit))
    )
    connection.close()
    return df


# ============================================================
# CUSTOMER MERCHANTS
# ============================================================

def set_merchant_flag(customer_id, merchant_name, flag):

    customer_id = str(customer_id).strip()
    merchant_name = str(merchant_name).strip()

    connection = get_connection()
    cursor = connection.cursor()

    if flag is None:
        cursor.execute(
            "DELETE FROM customer_merchants "
            "WHERE customer_id = ? AND merchant_name = ?",
            (customer_id, merchant_name)
        )
    else:
        cursor.execute(
            """
            INSERT INTO customer_merchants
            (customer_id, merchant_name, flag)
            VALUES (?, ?, ?)
            ON CONFLICT(customer_id, merchant_name)
            DO UPDATE SET flag = excluded.flag
            """,
            (customer_id, merchant_name, flag)
        )

    connection.commit()
    connection.close()


def get_merchant_flags(customer_id):

    connection = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM customer_merchants WHERE customer_id = ?",
        connection,
        params=(str(customer_id),)
    )
    connection.close()
    return df


def get_merchant_flag_map(customer_id):
    df = get_merchant_flags(customer_id)
    if df.empty:
        return {}
    return dict(zip(df["merchant_name"], df["flag"]))


# ============================================================
# TRANSACTION REQUEST WORKFLOW
# ============================================================

def _generate_txn_request_id():
    """Generate a unique transaction request ID."""
    return "TXNREQ-" + uuid.uuid4().hex[:10].upper()


def find_pending_transaction_request_duplicate(
    customer_id,
    request_type,
    transaction_id,
    subject="",
):
    """
    Look up an existing PENDING transaction request for the
    same (customer, type, transaction_id, subject) combo.
    """
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT * FROM transaction_requests
        WHERE customer_id = ?
          AND request_type = ?
          AND status = 'PENDING'
          AND IFNULL(transaction_id, '') = IFNULL(?, '')
          AND IFNULL(subject, '') = IFNULL(?, '')
        ORDER BY id DESC
        LIMIT 1
        """,
        (
            str(customer_id),
            str(request_type).upper(),
            str(transaction_id or ""),
            str(subject or ""),
        )
    )
    row = cursor.fetchone()
    connection.close()
    return dict(row) if row else None


def create_transaction_request(
    customer_id,
    user_id,
    request_type,
    transaction_id="",
    subject="",
    description="",
    reference_amount=0.0,
):
    """
    Create a new pending transaction request.

    Returns (request_record_dict, error_message).
    On duplicate, returns (existing_record, error_message).
    On success, error_message is None.
    """
    request_type = str(request_type).upper()

    # Duplicate check
    dup = find_pending_transaction_request_duplicate(
        customer_id, request_type, transaction_id, subject
    )
    if dup:
        return dup, (
            "Request Already Sent"
        )

    request_id = _generate_txn_request_id()

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO transaction_requests
        (request_id, customer_id, user_id, transaction_id,
         request_type, subject, description, reference_amount,
         status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
        """,
        (
            request_id,
            str(customer_id),
            str(user_id),
            str(transaction_id or ""),
            request_type,
            subject or "",
            description or "",
            float(reference_amount or 0.0),
            datetime.utcnow().isoformat(),
        )
    )

    cursor.execute(
        """
        INSERT INTO transaction_request_events
        (request_id, customer_id, event_type, actor_id, actor_role, note)
        VALUES (?, ?, 'CREATED', ?, 'customer', '')
        """,
        (request_id, str(customer_id), str(user_id))
    )

    connection.commit()
    connection.close()

    record = get_transaction_request(request_id)
    return record, None


def get_transaction_request(request_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()
    cursor.execute(
        "SELECT * FROM transaction_requests WHERE request_id = ?",
        (str(request_id),)
    )
    row = cursor.fetchone()
    connection.close()
    return dict(row) if row else None


def list_transaction_requests_for_customer(customer_id, limit=100):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()
    cursor.execute(
        """
        SELECT * FROM transaction_requests
        WHERE customer_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (str(customer_id), int(limit))
    )
    rows = [dict(r) for r in cursor.fetchall()]
    connection.close()
    return rows


def list_pending_transaction_requests(limit=200):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()
    cursor.execute(
        """
        SELECT * FROM transaction_requests
        WHERE status = 'PENDING'
        ORDER BY created_at ASC
        LIMIT ?
        """,
        (int(limit),)
    )
    rows = [dict(r) for r in cursor.fetchall()]
    connection.close()
    return rows


def list_all_transaction_requests(limit=200):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()
    cursor.execute(
        """
        SELECT * FROM transaction_requests
        ORDER BY id DESC
        LIMIT ?
        """,
        (int(limit),)
    )
    rows = [dict(r) for r in cursor.fetchall()]
    connection.close()
    return rows


def approve_transaction_request(request_id, admin_id, note=""):
    return _decide_transaction_request(
        request_id, admin_id, "APPROVED", note
    )


def reject_transaction_request(request_id, admin_id, note=""):
    if not note or not note.strip():
        return False, "A rejection reason is required."
    return _decide_transaction_request(
        request_id, admin_id, "REJECTED", note
    )


def _decide_transaction_request(request_id, admin_id, new_status, note=""):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()

    cursor.execute(
        "SELECT * FROM transaction_requests "
        "WHERE request_id = ? AND status = 'PENDING'",
        (str(request_id),)
    )
    row = cursor.fetchone()
    if not row:
        connection.close()
        return False, "Request not found or already processed."

    record = dict(row)

    cursor.execute(
        """
        UPDATE transaction_requests
        SET status = ?, decided_by = ?, decision_note = ?, decided_at = ?
        WHERE request_id = ?
        """,
        (
            new_status,
            str(admin_id),
            note or "",
            datetime.utcnow().isoformat(),
            str(request_id),
        )
    )

    cursor.execute(
        """
        INSERT INTO transaction_request_events
        (request_id, customer_id, event_type, actor_id, actor_role, note)
        VALUES (?, ?, ?, ?, 'admin', ?)
        """,
        (
            str(request_id),
            record["customer_id"],
            new_status,
            str(admin_id),
            note or "",
        )
    )

    connection.commit()
    connection.close()

    return True, f"Request {request_id} set to {new_status}."


def get_transaction_request_events(request_id, limit=50):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()
    cursor.execute(
        """
        SELECT * FROM transaction_request_events
        WHERE request_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (str(request_id), int(limit))
    )
    rows = [dict(r) for r in cursor.fetchall()]
    connection.close()
    return rows