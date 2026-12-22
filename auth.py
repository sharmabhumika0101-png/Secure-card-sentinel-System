# ============================================================
# AUTHENTICATION MODULE
# Signup + Login + User ID generation + Password reset
# + Password strength + Lockout + Force change + Change password
# + Roles (admin = only C001) + OTP-deferred activation
# + Auto-seed CSV customers as login users
# + User lookup helpers (by user_id, by email)
# ============================================================

import hashlib
import re
import secrets
import sqlite3
import string
from datetime import datetime, timedelta

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

AUTH_DB = "auth_users.db"

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15

# Only this Customer ID is admin.
ADMIN_CUSTOMER_ID = "C001"

# Default password for auto-seeded CSV customers
DEFAULT_SEED_PASSWORD = "Welcome@123"


# ============================================================
# DATABASE SETUP / MIGRATION
# ============================================================

def initialize_auth_db():
    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id              TEXT PRIMARY KEY,
            customer_id          TEXT NOT NULL,
            customer_name        TEXT NOT NULL,
            email                TEXT NOT NULL,
            password_hash        TEXT NOT NULL,
            created_at           TEXT NOT NULL,
            role                 TEXT DEFAULT 'customer',
            is_active            INTEGER DEFAULT 1,
            must_change_password INTEGER DEFAULT 0,
            failed_attempts      INTEGER DEFAULT 0,
            locked_until         TEXT,
            last_login           TEXT,
            alert_email          INTEGER DEFAULT 1,
            alert_on_review      INTEGER DEFAULT 0,
            alert_nominees       INTEGER DEFAULT 1,
            pending_activation   INTEGER DEFAULT 0
        )
        """
    )

    cur.execute("PRAGMA table_info(users)")
    existing_cols = {row[1] for row in cur.fetchall()}

    migrations = {
        "role":                 "TEXT DEFAULT 'customer'",
        "is_active":            "INTEGER DEFAULT 1",
        "must_change_password": "INTEGER DEFAULT 0",
        "failed_attempts":      "INTEGER DEFAULT 0",
        "locked_until":         "TEXT",
        "last_login":           "TEXT",
        "alert_email":          "INTEGER DEFAULT 1",
        "alert_on_review":      "INTEGER DEFAULT 0",
        "alert_nominees":       "INTEGER DEFAULT 1",
        "pending_activation":   "INTEGER DEFAULT 0",
    }

    for col, ddl in migrations.items():
        if col not in existing_cols:
            try:
                cur.execute(f"ALTER TABLE users ADD COLUMN {col} {ddl}")
            except sqlite3.OperationalError:
                pass

    conn.commit()
    conn.close()


# ============================================================
# ADMIN POLICY
# ============================================================

def enforce_admin_policy():
    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    cur.execute(
        "UPDATE users SET role = 'admin' WHERE customer_id = ?",
        (ADMIN_CUSTOMER_ID,)
    )
    cur.execute(
        "UPDATE users SET role = 'customer' WHERE customer_id != ?",
        (ADMIN_CUSTOMER_ID,)
    )
    conn.commit()
    conn.close()


# ============================================================
# USER ID GENERATION
# ============================================================

def generate_user_id(email: str, customer_id: str) -> str:
    raw = f"{email.strip().lower()}|{customer_id.strip()}"
    digest = hashlib.sha256(raw.encode()).hexdigest()[:10].upper()
    return f"USR{digest}"


# ============================================================
# CUSTOMER ID VALIDATION
# ============================================================

def customer_id_exists(df, customer_id: str) -> bool:
    if "customer_id" not in df.columns:
        return False
    ids = df["customer_id"].astype(str).str.strip()
    return str(customer_id).strip() in set(ids)


def get_customer_row_by_id(df, customer_id: str):
    rows = df[
        df["customer_id"].astype(str).str.strip()
        == str(customer_id).strip()
    ]
    return None if rows.empty else rows.iloc[0]


# ============================================================
# EMAIL VALIDATION
# ============================================================

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_REGEX.match(str(email).strip()))


# ============================================================
# PASSWORD STRENGTH
# ============================================================

def password_strength(password: str):
    issues = []
    score = 0
    pwd = str(password or "")

    if len(pwd) >= 8:
        score += 1
    else:
        issues.append("at least 8 characters")

    if re.search(r"[A-Z]", pwd):
        score += 1
    else:
        issues.append("one uppercase letter")

    if re.search(r"[a-z]", pwd):
        score += 1
    else:
        issues.append("one lowercase letter")

    if re.search(r"\d", pwd):
        score += 1
    else:
        issues.append("one digit")

    if re.search(r"[^A-Za-z0-9]", pwd):
        score += 1
    else:
        issues.append("one symbol")

    display_score = min(score, 4)
    labels = {
        0: "Very Weak",
        1: "Weak",
        2: "Fair",
        3: "Strong",
        4: "Very Strong",
    }
    return display_score, labels[display_score], issues


def is_strong_enough(password: str) -> bool:
    pwd = str(password or "")
    if len(pwd) < 8:
        return False
    if not re.search(r"[A-Z]", pwd):
        return False
    if not re.search(r"[a-z]", pwd):
        return False
    if not re.search(r"\d", pwd):
        return False
    return True


# ============================================================
# SIGNUP  (with deferred activation for OTP)
# ============================================================

def signup_user(df, customer_name, email, customer_id,
                password, confirm_password,
                defer_activation=False):

    customer_name = (customer_name or "").strip()
    email = (email or "").strip().lower()
    customer_id = (customer_id or "").strip()

    if not customer_name:
        return False, "Customer name is required.", None

    if not is_valid_email(email):
        return False, "Please enter a valid email address.", None

    if not customer_id:
        return False, "Customer ID is required.", None

    if not customer_id_exists(df, customer_id):
        return False, "Customer ID not found in our records.", None

    if not is_strong_enough(password):
        return (
            False,
            "Password must be at least 8 characters and include "
            "uppercase, lowercase, and a digit.",
            None
        )

    if password != confirm_password:
        return False, "Passwords do not match.", None

    user_id = generate_user_id(email, customer_id)

    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()

    cur.execute(
        "SELECT user_id, pending_activation FROM users "
        "WHERE email = ? AND customer_id = ?",
        (email, customer_id)
    )
    existing = cur.fetchone()

    if existing and not defer_activation:
        conn.close()
        return (
            False,
            "This email is already registered for this Customer ID.",
            None
        )

    role = "admin" if customer_id == ADMIN_CUSTOMER_ID else "customer"

    if defer_activation:
        is_active_value = 0
        pending_value = 1
    else:
        is_active_value = 1
        pending_value = 0

    cur.execute("DELETE FROM users WHERE user_id = ? AND pending_activation = 1",
                (user_id,))

    try:
        cur.execute(
            """
            INSERT INTO users
            (user_id, customer_id, customer_name, email,
             password_hash, created_at, role,
             is_active, pending_activation,
             must_change_password, failed_attempts)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0)
            """,
            (
                user_id,
                customer_id,
                customer_name,
                email,
                generate_password_hash(password),
                datetime.utcnow().isoformat(),
                role,
                is_active_value,
                pending_value,
            )
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return (
            False,
            "This account is already registered.",
            None
        )

    conn.close()
    return True, "Signup successful.", user_id


# ============================================================
# OTP ACTIVATION  (flip pending → active)
# ============================================================

def activate_pending_user(user_id: str) -> bool:
    """Flip is_active=1, pending_activation=0 after OTP verified."""
    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE users
        SET is_active = 1, pending_activation = 0
        WHERE user_id = ?
        """,
        (str(user_id).strip().upper(),)
    )
    changed = cur.rowcount > 0
    conn.commit()
    conn.close()
    return changed


def delete_pending_user(user_id: str):
    """Remove a pending (unverified) signup if OTP cancelled."""
    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM users WHERE user_id = ? AND pending_activation = 1",
        (str(user_id).strip().upper(),)
    )
    conn.commit()
    conn.close()


# ============================================================
# LOGIN (with lockout + active + pending check)
# ============================================================

def authenticate(user_id: str, password: str):

    user_id = (user_id or "").strip().upper()

    if not user_id or not password:
        return False, "User ID and password are required.", None

    conn = sqlite3.connect(AUTH_DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()

    if row is None:
        conn.close()
        return False, "User ID not found.", None

    row = dict(row)

    if int(row.get("pending_activation", 0)) == 1:
        conn.close()
        return (
            False,
            "Your account is pending OTP verification. "
            "Please complete signup verification.",
            None
        )

    if int(row.get("is_active", 1)) == 0:
        conn.close()
        return False, "Your account has been disabled. Contact admin.", None

    locked_until = row.get("locked_until")
    if locked_until:
        try:
            unlock_time = datetime.fromisoformat(locked_until)
            if datetime.utcnow() < unlock_time:
                remaining = (unlock_time - datetime.utcnow()).seconds // 60 + 1
                conn.close()
                return (
                    False,
                    f"Account locked due to failed attempts. "
                    f"Try again in {remaining} minute(s).",
                    None
                )
        except ValueError:
            pass

    if not check_password_hash(row["password_hash"], password):

        failed = int(row.get("failed_attempts", 0)) + 1

        if failed >= MAX_FAILED_ATTEMPTS:
            lock_until = (
                datetime.utcnow() + timedelta(minutes=LOCKOUT_MINUTES)
            ).isoformat()
            cur.execute(
                "UPDATE users SET failed_attempts = ?, locked_until = ? "
                "WHERE user_id = ?",
                (failed, lock_until, user_id)
            )
            conn.commit()
            conn.close()
            return (
                False,
                f"Too many failed attempts. Account locked for "
                f"{LOCKOUT_MINUTES} minutes.",
                None
            )

        cur.execute(
            "UPDATE users SET failed_attempts = ? WHERE user_id = ?",
            (failed, user_id)
        )
        conn.commit()
        conn.close()

        remaining = MAX_FAILED_ATTEMPTS - failed
        return (
            False,
            f"Incorrect password. {remaining} attempt(s) remaining.",
            None
        )

    cur.execute(
        "UPDATE users SET failed_attempts = 0, locked_until = NULL, "
        "last_login = ? WHERE user_id = ?",
        (datetime.utcnow().isoformat(), user_id)
    )
    conn.commit()
    conn.close()

    return True, "Login successful.", row


# ============================================================
# CHANGE PASSWORD
# ============================================================

def change_password(user_id: str, current_password: str, new_password: str):

    user_id = (user_id or "").strip().upper()

    if not user_id or not current_password or not new_password:
        return False, "All fields are required."

    if not is_strong_enough(new_password):
        return (
            False,
            "New password must be at least 8 characters with "
            "uppercase, lowercase, and a digit."
        )

    if current_password == new_password:
        return False, "New password must be different."

    conn = sqlite3.connect(AUTH_DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()

    if row is None:
        conn.close()
        return False, "User not found."

    if not check_password_hash(row["password_hash"], current_password):
        conn.close()
        return False, "Current password is incorrect."

    cur.execute(
        "UPDATE users SET password_hash = ?, must_change_password = 0 "
        "WHERE user_id = ?",
        (generate_password_hash(new_password), user_id)
    )
    conn.commit()
    conn.close()

    return True, "Password changed successfully."


# ============================================================
# PASSWORD RESET
# ============================================================

def generate_temp_password(length=10):
    alphabet = string.ascii_letters + string.digits + "!@#$%"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def reset_password(user_id: str, email: str):

    user_id = (user_id or "").strip().upper()
    email = (email or "").strip().lower()

    if not user_id:
        return False, "User ID is required.", None

    if not email:
        return False, "Registered email is required.", None

    conn = sqlite3.connect(AUTH_DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()

    if row is None:
        conn.close()
        return False, "No account found with that User ID.", None

    if str(row["email"]).strip().lower() != email:
        conn.close()
        return (
            False,
            "Email does not match the one registered for this User ID.",
            None
        )

    new_password = generate_temp_password()

    cur.execute(
        "UPDATE users SET password_hash = ?, must_change_password = 1, "
        "failed_attempts = 0, locked_until = NULL WHERE user_id = ?",
        (generate_password_hash(new_password), user_id)
    )
    conn.commit()

    customer_name = row["customer_name"]
    conn.close()

    return True, customer_name, new_password


# ============================================================
# ALERT PREFERENCES
# ============================================================

def get_alert_preferences(user_id: str):
    conn = sqlite3.connect(AUTH_DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT alert_email, alert_on_review, alert_nominees "
        "FROM users WHERE user_id = ?",
        (str(user_id).strip().upper(),)
    )
    row = cur.fetchone()
    conn.close()

    if row is None:
        return {
            "alert_email": 1,
            "alert_on_review": 0,
            "alert_nominees": 1,
        }

    return dict(row)


def update_alert_preferences(user_id, alert_email, alert_on_review,
                             alert_nominees):
    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    cur.execute(
        "UPDATE users SET alert_email = ?, alert_on_review = ?, "
        "alert_nominees = ? WHERE user_id = ?",
        (
            int(bool(alert_email)),
            int(bool(alert_on_review)),
            int(bool(alert_nominees)),
            str(user_id).strip().upper()
        )
    )
    conn.commit()
    conn.close()


# ============================================================
# ADMIN FUNCTIONS
# ============================================================

def get_all_users():
    conn = sqlite3.connect(AUTH_DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT user_id, customer_id, customer_name, email, role, "
        "is_active, must_change_password, failed_attempts, "
        "locked_until, last_login, created_at, pending_activation "
        "FROM users ORDER BY created_at DESC"
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def set_user_active(user_id: str, is_active: bool):
    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    cur.execute(
        "UPDATE users SET is_active = ? WHERE user_id = ?",
        (int(bool(is_active)), str(user_id).strip().upper())
    )
    conn.commit()
    conn.close()


def unlock_user(user_id: str):
    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    cur.execute(
        "UPDATE users SET failed_attempts = 0, locked_until = NULL "
        "WHERE user_id = ?",
        (str(user_id).strip().upper(),)
    )
    conn.commit()
    conn.close()


def set_user_role(user_id: str, role: str):
    if role not in ("customer", "admin"):
        return

    conn = sqlite3.connect(AUTH_DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT customer_id FROM users WHERE user_id = ?",
        (str(user_id).strip().upper(),)
    )
    row = cur.fetchone()

    if row is None:
        conn.close()
        return

    if (
        str(row["customer_id"]).strip() == ADMIN_CUSTOMER_ID
        and role != "admin"
    ):
        conn.close()
        return

    cur.execute(
        "UPDATE users SET role = ? WHERE user_id = ?",
        (role, str(user_id).strip().upper())
    )
    conn.commit()
    conn.close()


def is_primary_admin_customer(customer_id: str) -> bool:
    return str(customer_id).strip() == ADMIN_CUSTOMER_ID


# ============================================================
# AUTO-SEED CSV CUSTOMERS AS LOGIN USERS
# ============================================================

def seed_customers_from_csv(df, default_password=None):
    """
    Ensure every customer in the CSV has a login account.

    - Existing accounts (matched by customer_id OR email) are left alone.
    - New accounts get `default_password` (default: Welcome@123).
    - C001 is created with role='admin'.
    - All seeded accounts start with must_change_password = 1
      so the user is forced to set their own password on first login.

    Returns dict with keys:
        created, skipped, invalid, admin_created, created_users
    """

    password = default_password or DEFAULT_SEED_PASSWORD

    result = {
        "created": 0,
        "skipped": 0,
        "invalid": 0,
        "admin_created": False,
        "created_users": [],
    }

    if df is None or df.empty:
        return result

    if "customer_id" not in df.columns or "email" not in df.columns:
        return result

    conn = sqlite3.connect(AUTH_DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    for _, row in df.iterrows():
        customer_id = str(row.get("customer_id", "")).strip()
        email = str(row.get("email", "")).strip().lower()
        customer_name = str(row.get("name", "") or "").strip() or "Customer"

        if not customer_id or not email or "@" not in email:
            result["invalid"] += 1
            continue

        cur.execute(
            "SELECT user_id FROM users "
            "WHERE customer_id = ? OR LOWER(email) = ?",
            (customer_id, email)
        )
        if cur.fetchone():
            result["skipped"] += 1
            continue

        user_id = generate_user_id(email, customer_id)
        role = "admin" if customer_id == ADMIN_CUSTOMER_ID else "customer"

        try:
            cur.execute(
                """
                INSERT INTO users
                (user_id, customer_id, customer_name, email,
                 password_hash, created_at, role,
                 is_active, pending_activation,
                 must_change_password, failed_attempts)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, 0, 1, 0)
                """,
                (
                    user_id,
                    customer_id,
                    customer_name,
                    email,
                    generate_password_hash(password),
                    datetime.utcnow().isoformat(),
                    role,
                )
            )
            result["created"] += 1
            result["created_users"].append(
                (user_id, customer_id, email)
            )
            if role == "admin":
                result["admin_created"] = True

        except sqlite3.IntegrityError:
            result["skipped"] += 1

    conn.commit()
    conn.close()
    return result


# ============================================================
# USER LOOKUP HELPERS  (used by app.py for nominee workflow)
# ============================================================

def get_user_by_id(user_id):
    """Fetch a single user record by user_id."""
    conn = sqlite3.connect(AUTH_DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM users WHERE user_id = ?",
        (str(user_id or "").strip().upper(),)
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_by_email(email):
    """Fetch a single user record by email (case-insensitive)."""
    conn = sqlite3.connect(AUTH_DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM users WHERE LOWER(email) = ?",
        (str(email or "").strip().lower(),)
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None