# ============================================================
# ADMIN CUSTOMER PROFILE MANAGEMENT
#
# Admin can view & edit customer details (name, email, phone,
# location, card metadata) that come from customer_spending.csv.
# Any edit creates a "profile_audit" row and triggers a
# customer email alert (via gmail_alert.send_profile_update_email).
#
# Stored as an SQLite override table (`customer_overrides`) that
# is layered on top of the CSV at load time. This means the CSV
# stays the source of truth for banking history, while admin
# edits persist across restarts without touching the CSV file.
#
# + ADDED: Brand-new customer onboarding.
#   create_new_customer() appends a new row to customer_spending.csv
#   and creates the auth.users login record with a temp password.
#
# + FIXED: CSV row is filtered to match existing headers only,
#   so missing columns (avg_amount, min_amount, max_amount,
#   profile_location) no longer crash the write.
# ============================================================

import csv
import os
import secrets
import sqlite3
import string
from datetime import datetime

import pandas as pd

from config import DATABASE_FILE


def _get_connection():
    return sqlite3.connect(DATABASE_FILE, check_same_thread=False)


def initialize_customer_admin_db():
    conn = _get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS customer_overrides (
            customer_id     TEXT PRIMARY KEY,
            name            TEXT,
            email           TEXT,
            phone           TEXT,
            usual_location  TEXT,
            card_last4      TEXT,
            card_number     TEXT,
            card_expiry     TEXT,
            card_type       TEXT,
            updated_by      TEXT,
            updated_at      TEXT
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS customer_profile_audit (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id     TEXT NOT NULL,
            field_name      TEXT NOT NULL,
            old_value       TEXT,
            new_value       TEXT,
            changed_by      TEXT,
            changed_at      TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    conn.commit()
    conn.close()


EDITABLE_FIELDS = [
    "name",
    "email",
    "phone",
    "usual_location",
    "card_last4",
    "card_number",
    "card_expiry",
    "card_type",
]


def get_override(customer_id):
    conn = _get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM customer_overrides WHERE customer_id = ?",
        (str(customer_id),)
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_overrides():
    conn = _get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM customer_overrides", conn
    )
    conn.close()
    return df


def save_override(customer_id, updates, admin_id):
    """
    Save admin edits. Only EDITABLE_FIELDS are honoured.
    Logs every changed field in customer_profile_audit.

    Returns (ok: bool, error: str|None, changed_fields: list)
    """
    customer_id = str(customer_id)
    cleaned = {}
    for field in EDITABLE_FIELDS:
        if field in updates:
            val = updates[field]
            cleaned[field] = "" if val is None else str(val).strip()

    if not cleaned:
        return False, "No editable fields provided.", []

    existing = get_override(customer_id) or {}

    changed = []
    for field, new_val in cleaned.items():
        old_val = str(existing.get(field) or "")
        if old_val != new_val:
            changed.append({
                "field": field,
                "old": old_val,
                "new": new_val,
            })

    if not changed:
        return True, None, []  # nothing to do

    now = datetime.utcnow().isoformat()

    conn = _get_connection()
    cur = conn.cursor()

    # Upsert the row
    merged = dict(existing)
    merged.update(cleaned)
    merged["customer_id"] = customer_id
    merged["updated_by"] = str(admin_id)
    merged["updated_at"] = now

    cols = ["customer_id"] + EDITABLE_FIELDS + ["updated_by", "updated_at"]
    placeholders = ",".join(["?"] * len(cols))
    updates_sql = ",".join(
        [f"{c}=excluded.{c}" for c in cols if c != "customer_id"]
    )

    cur.execute(
        f"""
        INSERT INTO customer_overrides ({','.join(cols)})
        VALUES ({placeholders})
        ON CONFLICT(customer_id) DO UPDATE SET
            {updates_sql}
        """,
        tuple(merged.get(c) or "" for c in cols),
    )

    # Audit each changed field
    for c in changed:
        cur.execute(
            """
            INSERT INTO customer_profile_audit
            (customer_id, field_name, old_value, new_value,
             changed_by, changed_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (customer_id, c["field"], c["old"], c["new"],
             str(admin_id), now)
        )

    conn.commit()
    conn.close()

    return True, None, changed


def get_profile_audit(customer_id, limit=200):
    conn = _get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM customer_profile_audit
        WHERE customer_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (str(customer_id), int(limit))
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def apply_overrides_to_dataframe(df):
    """
    Layer the override table on top of the CSV-loaded DataFrame.

    Called once after load_transactions() so all downstream code
    (profile building, transaction gen, etc.) sees admin edits.
    """
    try:
        overrides = get_all_overrides()
    except Exception:
        return df

    if overrides is None or overrides.empty:
        return df

    df = df.copy()
    df["customer_id"] = df["customer_id"].astype(str).str.strip()
    overrides["customer_id"] = overrides["customer_id"].astype(str).str.strip()

    for _, row in overrides.iterrows():
        cid = row["customer_id"]
        mask = df["customer_id"] == cid
        if not mask.any():
            continue
        for field in EDITABLE_FIELDS:
            val = row.get(field)
            if val is None or str(val).strip() == "":
                continue
            if field in df.columns:
                df.loc[mask, field] = val

    return df


# ============================================================
# NEW: BRAND-NEW CUSTOMER ONBOARDING
# ============================================================

def _read_csv_headers(csv_path: str) -> list:
    """Return the CSV header row, or [] if file missing/empty."""
    if not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0:
        return []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames or []


def customer_id_exists(customer_id: str, csv_path: str) -> bool:
    """True if this customer_id already exists in the CSV."""
    if not os.path.exists(csv_path):
        return False
    with open(csv_path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if str(row.get("customer_id", "")).strip() == str(customer_id).strip():
                return True
    return False


def email_exists_in_csv(email: str, csv_path: str) -> bool:
    """True if email already belongs to a customer in the CSV."""
    if not os.path.exists(csv_path):
        return False
    email = str(email).strip().lower()
    with open(csv_path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if str(row.get("email", "")).strip().lower() == email:
                return True
    return False


def _generate_temp_password(length: int = 12) -> str:
    """Generate a strong random password meeting all policy rules."""
    upper = string.ascii_uppercase
    lower = string.ascii_lowercase
    digits = string.digits
    symbols = "!@#$%&*"
    alphabet = upper + lower + digits + symbols

    while True:
        pwd = "".join(secrets.choice(alphabet) for _ in range(length))
        if (any(c in upper for c in pwd)
                and any(c in lower for c in pwd)
                and any(c in digits for c in pwd)):
            return pwd


def _remove_csv_row(customer_id: str, csv_path: str) -> None:
    """Internal helper — remove a row (used for rollback)."""
    if not os.path.exists(csv_path):
        return
    rows = []
    headers = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        for row in reader:
            if str(row.get("customer_id", "")).strip() == str(customer_id).strip():
                continue
            rows.append(row)

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def create_new_customer(
    customer_id: str,
    name: str,
    email: str,
    phone: str,
    location: str,
    card_type: str,
    card_number: str,
    card_expiry: str,
    avg_amount: float,
    min_amount: float,
    max_amount: float,
    csv_path: str,
    admin_id: str,
) -> tuple[bool, str, dict]:
    """
    Create a brand-new customer.

    Behavior:
      • If the CSV already exists, only columns present in its
        header are written (extra fields are silently dropped).
      • If the CSV does not exist, a full default schema is used.

    Returns:
        (success, message, extras)
        extras = {
            "customer_id": "...",
            "email": "...",
            "temp_password": "...",   # only on success
            "user_id": "...",
        }
    """
    # ---- Sanitize ----
    customer_id = str(customer_id).strip().upper()
    name        = str(name).strip()
    email       = str(email).strip().lower()
    phone       = str(phone).strip()
    location    = str(location).strip()
    card_number_clean = str(card_number).replace(" ", "").replace("-", "")

    # ---- Validate ----
    if not customer_id:
        return False, "Customer ID is required.", {}
    if not name:
        return False, "Customer name is required.", {}
    if not email or "@" not in email or "." not in email.split("@")[-1]:
        return False, "A valid email is required.", {}
    if not phone.isdigit() and not phone.replace("+", "").isdigit():
        return False, "Phone must contain digits only.", {}
    if len(card_number_clean) < 12 or not card_number_clean.isdigit():
        return False, "Card number must be 12+ digits.", {}
    if max_amount < avg_amount or avg_amount < min_amount:
        return False, "Amounts must satisfy: min ≤ avg ≤ max.", {}

    # ---- Uniqueness checks ----
    if customer_id_exists(customer_id, csv_path):
        return False, f"Customer ID '{customer_id}' already exists.", {}
    if email_exists_in_csv(email, csv_path):
        return False, f"Email '{email}' is already registered.", {}

    # ---- Ensure auth.users has no conflict ----
    try:
        from auth import get_all_users
        for u in get_all_users():
            if str(u.get("email", "")).strip().lower() == email:
                return False, f"An account with '{email}' already exists.", {}
            if str(u.get("customer_id", "")).strip() == customer_id:
                return False, (
                    f"An account with Customer ID '{customer_id}' "
                    f"already exists."
                ), {}
    except Exception:
        pass

    # ---- Resolve CSV headers ----
    headers = _read_csv_headers(csv_path)
    file_exists = os.path.exists(csv_path) and os.path.getsize(csv_path) > 0

    if not headers:
        # Brand-new CSV → use the full default schema
        headers = [
            "customer_id", "name", "email", "phone",
            "card_number", "card_last4", "card_type", "card_expiry",
            "usual_location", "profile_location",
            "usual_start_hour", "usual_end_hour",
            "min_amount", "avg_amount", "max_amount",
        ]
        file_exists = False

    # ---- Build a "full" row of everything we have ----
    last4 = card_number_clean[-4:]
    full_row = {
        "customer_id":      customer_id,
        "name":             name,
        "email":            email,
        "phone":            phone,
        "card_number":      card_number_clean,
        "card_last4":       last4,
        "card_type":        str(card_type).upper(),
        "card_expiry":      str(card_expiry).strip(),
        "usual_location":   location,
        "profile_location": location,
        "usual_start_hour": 8,
        "usual_end_hour":   22,
        "min_amount":       float(min_amount),
        "avg_amount":       float(avg_amount),
        "max_amount":       float(max_amount),
    }

    # ── KEY FIX ──────────────────────────────────────────────────
    # Only keep the keys that actually exist in the CSV header.
    # This prevents the "dict contains fields not in fieldnames"
    # error when the CSV is missing some columns.
    # ─────────────────────────────────────────────────────────────
    new_row = {h: full_row.get(h, "") for h in headers}

    # ---- Append to CSV ----
    try:
        with open(csv_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=headers,
                extrasaction="ignore",   # belt & braces
            )
            if not file_exists:
                writer.writeheader()
            writer.writerow(new_row)
    except Exception as e:
        return False, f"Failed to write customer CSV: {e}", {}

    # ---- Create auth.users record with temp password ----
    temp_password = _generate_temp_password()
    user_id = ""

    try:
        from auth import AUTH_DB
        from werkzeug.security import generate_password_hash

        conn = sqlite3.connect(AUTH_DB)
        cur = conn.cursor()

        # Build a unique user_id
        cur.execute("SELECT MAX(rowid) FROM users")
        n = (cur.fetchone()[0] or 0) + 1
        user_id = f"USR{n:010d}"

        cur.execute(
            """
            INSERT INTO users (
                user_id, customer_id, customer_name, email,
                password_hash, role, is_active,
                must_change_password, pending_activation,
                failed_attempts, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id, customer_id, name, email,
                generate_password_hash(temp_password),
                "customer", 1,
                1, 0,
                0,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conn.commit()
        conn.close()
    except Exception as e:
        # Roll back the CSV row on failure
        try:
            _remove_csv_row(customer_id, csv_path)
        except Exception:
            pass
        return False, f"Failed to create login account: {e}", {}

    # ---- Audit log (non-blocking) ----
    try:
        conn = _get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO customer_profile_audit
            (customer_id, field_name, old_value, new_value,
             changed_by, changed_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                customer_id, "__create__", "",
                f"New customer created: {name} <{email}>",
                str(admin_id),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass

    return (
        True,
        f"✅ Customer '{customer_id}' ({name}) created successfully.",
        {
            "customer_id": customer_id,
            "email": email,
            "temp_password": temp_password,
            "user_id": user_id,
        },
    )