# ============================================================
# OTP AUTHENTICATION MODULE
# OTP generation, storage, verification for signup + login
# ============================================================

import random
import sqlite3
from datetime import datetime, timedelta, timezone

from auth import AUTH_DB

OTP_LENGTH = 6
OTP_EXPIRY_MINUTES = 5
MAX_OTP_ATTEMPTS = 5
RESEND_COOLDOWN_SECONDS = 30


# ============================================================
# DATABASE SETUP
# ============================================================

def initialize_otp_db():
    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS otp_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            identifier TEXT NOT NULL,
            otp_code TEXT NOT NULL,
            purpose TEXT NOT NULL,
            attempts INTEGER DEFAULT 0,
            is_used INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_otp_identifier
        ON otp_codes(identifier, purpose)
    """)
    conn.commit()
    conn.close()


# ============================================================
# HELPERS
# ============================================================

def _now():
    return datetime.now(timezone.utc)


def generate_otp() -> str:
    """Return a zero-padded 6-digit numeric OTP."""
    return str(random.randint(0, 10 ** OTP_LENGTH - 1)).zfill(OTP_LENGTH)


def _invalidate_previous(identifier, purpose):
    """Mark any prior unused OTPs for this identifier/purpose as used."""
    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE otp_codes
        SET is_used = 1
        WHERE identifier = ? AND purpose = ? AND is_used = 0
        """,
        (identifier, purpose),
    )
    conn.commit()
    conn.close()


def create_otp(identifier: str, purpose: str) -> str:
    """Generate a fresh OTP, store it, and return the code."""
    initialize_otp_db()
    _invalidate_previous(identifier, purpose)

    otp = generate_otp()
    now = _now()
    expires = now + timedelta(minutes=OTP_EXPIRY_MINUTES)

    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO otp_codes
            (identifier, otp_code, purpose, attempts,
             is_used, created_at, expires_at)
        VALUES (?, ?, ?, 0, 0, ?, ?)
        """,
        (identifier, otp, purpose, now.isoformat(), expires.isoformat()),
    )
    conn.commit()
    conn.close()
    return otp


def get_last_otp_time(identifier: str, purpose: str):
    """Return created_at of most recent OTP, or None."""
    initialize_otp_db()
    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT created_at FROM otp_codes
        WHERE identifier = ? AND purpose = ?
        ORDER BY id DESC LIMIT 1
        """,
        (identifier, purpose),
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    try:
        return datetime.fromisoformat(row[0])
    except Exception:
        return None


def can_resend(identifier: str, purpose: str) -> bool:
    """Enforce resend cooldown."""
    last = get_last_otp_time(identifier, purpose)
    if last is None:
        return True
    return (_now() - last).total_seconds() >= RESEND_COOLDOWN_SECONDS


def verify_otp(identifier: str, purpose: str, submitted: str):
    """Returns (success: bool, message: str). Consumes OTP on success."""
    initialize_otp_db()
    submitted = (submitted or "").strip()

    if not submitted:
        return False, "Please enter the OTP."

    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, otp_code, attempts, expires_at
        FROM otp_codes
        WHERE identifier = ? AND purpose = ? AND is_used = 0
        ORDER BY id DESC LIMIT 1
        """,
        (identifier, purpose),
    )
    row = cur.fetchone()

    if not row:
        conn.close()
        return False, "No active OTP found. Please request a new one."

    otp_id, real_code, attempts, expires_at = row

    try:
        expires = datetime.fromisoformat(expires_at)
    except Exception:
        expires = _now() - timedelta(seconds=1)

    if _now() > expires:
        cur.execute("UPDATE otp_codes SET is_used = 1 WHERE id = ?", (otp_id,))
        conn.commit()
        conn.close()
        return False, "OTP expired. Please request a new one."

    if attempts >= MAX_OTP_ATTEMPTS:
        cur.execute("UPDATE otp_codes SET is_used = 1 WHERE id = ?", (otp_id,))
        conn.commit()
        conn.close()
        return False, "Too many failed attempts. Request a new OTP."

    if submitted != real_code:
        cur.execute(
            "UPDATE otp_codes SET attempts = attempts + 1 WHERE id = ?",
            (otp_id,),
        )
        conn.commit()
        remaining = MAX_OTP_ATTEMPTS - (attempts + 1)
        conn.close()
        return False, f"Incorrect OTP. {remaining} attempt(s) left."

    cur.execute("UPDATE otp_codes SET is_used = 1 WHERE id = ?", (otp_id,))
    conn.commit()
    conn.close()
    return True, "OTP verified."


def clear_otps(identifier: str, purpose: str = None):
    """Utility to clear OTPs after successful verification."""
    initialize_otp_db()
    conn = sqlite3.connect(AUTH_DB)
    cur = conn.cursor()
    if purpose:
        cur.execute(
            "DELETE FROM otp_codes WHERE identifier = ? AND purpose = ?",
            (identifier, purpose),
        )
    else:
        cur.execute("DELETE FROM otp_codes WHERE identifier = ?", (identifier,))
    conn.commit()
    conn.close()