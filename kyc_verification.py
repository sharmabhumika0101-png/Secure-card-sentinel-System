# ============================================================
# KYC VERIFICATION MODULE
# ============================================================
"""
End-to-end KYC (Know Your Customer) verification system.

Provides:
  - DB initialisation
  - Admin → Customer request flow (token generation + email)
  - Public KYC form submission (token validated, docs stored)
  - Admin review workflow: mark_under_review / approve / reject
  - Customer-facing status lookup
  - Full audit history

Statuses:
  NOT_REQUESTED → PENDING → SUBMITTED → UNDER_REVIEW
                → VERIFIED | REJECTED | EXPIRED
"""

import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone, date
from typing import Optional, Dict, Any, List


# ============================================================
# CONSTANTS
# ============================================================

KYC_NOT_REQUESTED = "NOT_REQUESTED"
KYC_PENDING       = "PENDING"
KYC_SUBMITTED     = "SUBMITTED"
KYC_UNDER_REVIEW  = "UNDER_REVIEW"
KYC_VERIFIED      = "VERIFIED"
KYC_REJECTED      = "REJECTED"
KYC_EXPIRED       = "EXPIRED"

ALL_KYC_STATUSES = [
    KYC_NOT_REQUESTED,
    KYC_PENDING,
    KYC_SUBMITTED,
    KYC_UNDER_REVIEW,
    KYC_VERIFIED,
    KYC_REJECTED,
    KYC_EXPIRED,
]

GOVT_ID_TYPES = [
    "Aadhaar Card",
    "PAN Card",
    "Passport",
    "Driving Licence",
    "Voter ID",
]

KYC_TOKEN_EXPIRY_HOURS = 72
KYC_MAX_FILE_MB = 5

# ------------------------------------------------------------
# DB PATH (colocated with the rest of the SQLite files)
# ------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KYC_DB = os.path.join(BASE_DIR, "kyc_verification.db")

# Uploads dir for the two required documents
UPLOAD_DIR = os.path.join(BASE_DIR, "kyc_uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ============================================================
# DB HELPERS
# ============================================================

def _connect():
    conn = sqlite3.connect(KYC_DB)
    conn.row_factory = sqlite3.Row
    return conn


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


# ============================================================
# INITIALISE DB
# ============================================================

def initialize_kyc_db() -> None:
    """Create the KYC tables if they don't exist."""
    conn = _connect()
    cur = conn.cursor()

    # Main applications table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS kyc_applications (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id          TEXT    UNIQUE NOT NULL,
            customer_id         TEXT    NOT NULL,
            customer_email      TEXT    NOT NULL,
            token               TEXT    UNIQUE NOT NULL,
            status              TEXT    NOT NULL DEFAULT 'PENDING',

            -- Form data
            full_legal_name     TEXT,
            date_of_birth       TEXT,
            phone               TEXT,
            residential_address TEXT,
            id_type             TEXT,

            -- Uploaded files
            id_file_path        TEXT,
            id_file_name        TEXT,
            addr_file_path      TEXT,
            addr_file_name      TEXT,

            consent_given       INTEGER DEFAULT 0,

            -- Workflow
            token_expires_at    TEXT,
            submitted_at        TEXT,
            reviewed_at         TEXT,
            reviewed_by         TEXT,
            decision_note       TEXT,

            created_at          TEXT    NOT NULL,
            updated_at          TEXT    NOT NULL
        )
    """)

    # Audit trail
    cur.execute("""
        CREATE TABLE IF NOT EXISTS kyc_audit_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id  TEXT    NOT NULL,
            customer_id TEXT    NOT NULL,
            action      TEXT    NOT NULL,
            actor       TEXT,
            note        TEXT,
            created_at  TEXT    NOT NULL
        )
    """)

    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_kyc_customer "
        "ON kyc_applications(customer_id)"
    )
    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_kyc_status "
        "ON kyc_applications(status)"
    )

    conn.commit()
    conn.close()


# ============================================================
# AUDIT HELPER
# ============================================================

def _log_audit(request_id, customer_id, action, actor=None, note=None):
    try:
        conn = _connect()
        conn.execute(
            "INSERT INTO kyc_audit_log "
            "(request_id, customer_id, action, actor, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (request_id, customer_id, action, actor, note, _now_iso()),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


# ============================================================
# TOKEN HELPERS
# ============================================================

def _generate_request_id() -> str:
    return "KYC-" + datetime.now().strftime("%Y%m%d") + "-" + \
           secrets.token_hex(3).upper()


def _generate_token() -> str:
    return secrets.token_urlsafe(32)


def _expiry_iso() -> str:
    return (
        datetime.now(timezone.utc) + timedelta(hours=KYC_TOKEN_EXPIRY_HOURS)
    ).strftime("%Y-%m-%d %H:%M:%S")


def _is_expired(token_expires_at: Optional[str]) -> bool:
    if not token_expires_at:
        return False
    try:
        exp = datetime.strptime(token_expires_at, "%Y-%m-%d %H:%M:%S")
        return datetime.now(timezone.utc).replace(tzinfo=None) > exp
    except Exception:
        return False


# ============================================================
# CREATE KYC REQUEST (ADMIN SIDE)
# ============================================================

def create_kyc_request(customer_id: str,
                       customer_email: str,
                       admin_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Admin creates a KYC request for a customer.
    Returns dict with request_id, token, and a ready-to-send link.
    """
    conn = _connect()
    cur = conn.cursor()

    # Reject if a non-terminal request already exists
    cur.execute(
        "SELECT status, request_id FROM kyc_applications "
        "WHERE customer_id = ? "
        "AND status IN ('PENDING','SUBMITTED','UNDER_REVIEW') "
        "ORDER BY id DESC LIMIT 1",
        (str(customer_id).strip(),),
    )
    existing = cur.fetchone()
    if existing:
        conn.close()
        return {
            "ok": False,
            "error": (
                f"Active KYC request already exists: "
                f"{existing['request_id']} ({existing['status']})"
            ),
        }

    request_id = _generate_request_id()
    token = _generate_token()
    now = _now_iso()
    expires = _expiry_iso()

    cur.execute(
        """
        INSERT INTO kyc_applications (
            request_id, customer_id, customer_email, token,
            status, token_expires_at, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            request_id, str(customer_id).strip(), customer_email,
            token, KYC_PENDING, expires, now, now,
        ),
    )
    conn.commit()
    conn.close()

    _log_audit(request_id, customer_id, "REQUEST_CREATED", admin_id,
               "Admin issued KYC request.")

    return {
        "ok": True,
        "request_id": request_id,
        "token": token,
        "customer_id": customer_id,
        "customer_email": customer_email,
        "link": f"?kyc_token={token}",
        "expires_at": expires,
    }


# ============================================================
# VALIDATE TOKEN (PUBLIC FORM GATE)
# ============================================================

def validate_kyc_token(raw_token: str) -> Optional[Dict[str, Any]]:
    """
    Given a token, return the matching row (as dict) if still valid.
    Marks the request EXPIRED if the token is past its expiry.
    Returns None if not found, already used, or expired.
    """
    if not raw_token:
        return None

    conn = _connect()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM kyc_applications WHERE token = ?",
        (str(raw_token).strip(),),
    )
    row = cur.fetchone()

    if row is None:
        conn.close()
        return None

    data = dict(row)
    status = data.get("status")

    # Already used / submitted / done
    if status in (KYC_SUBMITTED, KYC_UNDER_REVIEW,
                  KYC_VERIFIED, KYC_REJECTED):
        conn.close()
        return None

    # Expired token
    if _is_expired(data.get("token_expires_at")):
        cur.execute(
            "UPDATE kyc_applications SET status = ?, updated_at = ? "
            "WHERE id = ?",
            (KYC_EXPIRED, _now_iso(), data["id"]),
        )
        conn.commit()
        conn.close()
        return None

    conn.close()
    return data


# ============================================================
# SUBMIT KYC APPLICATION (PUBLIC FORM)
# ============================================================

def _save_upload(uploaded_file, prefix: str) -> Optional[Dict[str, str]]:
    """Save an UploadedFile (Streamlit) to disk. Returns name/path dict."""
    if uploaded_file is None:
        return None

    try:
        raw = uploaded_file.getvalue()
    except AttributeError:
        try:
            raw = uploaded_file.read()
        except Exception:
            return None

    if not raw:
        return None

    if len(raw) > KYC_MAX_FILE_MB * 1024 * 1024:
        raise ValueError(
            f"File exceeds {KYC_MAX_FILE_MB} MB limit."
        )

    safe_name = (uploaded_file.name or "upload.bin").replace("/", "_") \
                                                    .replace("\\", "_")
    fname = f"{prefix}_{secrets.token_hex(6)}_{safe_name}"
    fpath = os.path.join(UPLOAD_DIR, fname)

    with open(fpath, "wb") as fh:
        fh.write(raw)

    return {"name": safe_name, "path": fpath}


def submit_kyc_application(raw_token: str,
                           full_legal_name: str,
                           date_of_birth,
                           phone: str,
                           residential_address: str,
                           id_type: str,
                           id_file,
                           address_file,
                           consent_given: bool) -> tuple:
    """
    Submit the KYC form. Returns (ok: bool, message: str).
    """
    row = validate_kyc_token(raw_token)
    if row is None:
        return False, "Invalid or expired KYC link."

    # Required fields
    if not full_legal_name or not str(full_legal_name).strip():
        return False, "Full legal name is required."
    if date_of_birth is None:
        return False, "Date of birth is required."
    if not phone or not str(phone).strip():
        return False, "Phone number is required."
    if not residential_address or not str(residential_address).strip():
        return False, "Residential address is required."
    if not id_type or not str(id_type).strip():
        return False, "Government ID type is required."
    if id_file is None:
        return False, "Identity document upload is required."
    if address_file is None:
        return False, "Address proof upload is required."
    if not consent_given:
        return False, "You must provide consent before submitting."

    # Save files
    try:
        id_saved = _save_upload(id_file, "id")
        addr_saved = _save_upload(address_file, "addr")
    except ValueError as exc:
        return False, str(exc)
    except Exception as exc:
        return False, f"File upload failed: {exc}"

    if not id_saved or not addr_saved:
        return False, "File upload failed — one or both files were empty."

    # Normalise DOB
    if isinstance(date_of_birth, (date, datetime)):
        dob_str = date_of_birth.isoformat()[:10]
    else:
        dob_str = str(date_of_birth)

    now = _now_iso()

    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE kyc_applications SET
            status              = ?,
            full_legal_name     = ?,
            date_of_birth       = ?,
            phone               = ?,
            residential_address = ?,
            id_type             = ?,
            id_file_path        = ?,
            id_file_name        = ?,
            addr_file_path      = ?,
            addr_file_name      = ?,
            consent_given       = 1,
            submitted_at        = ?,
            updated_at          = ?
        WHERE token = ?
        """,
        (
            KYC_SUBMITTED,
            str(full_legal_name).strip(),
            dob_str,
            str(phone).strip(),
            str(residential_address).strip(),
            str(id_type).strip(),
            id_saved["path"], id_saved["name"],
            addr_saved["path"], addr_saved["name"],
            now, now,
            str(raw_token).strip(),
        ),
    )
    conn.commit()
    conn.close()

    _log_audit(row["request_id"], row["customer_id"],
               "APPLICATION_SUBMITTED", None,
               "Customer submitted KYC form + documents.")

    return True, "KYC application submitted successfully."


# ============================================================
# STATUS LOOKUP
# ============================================================

def _row_to_dict(row) -> Optional[Dict[str, Any]]:
    if row is None:
        return None
    return dict(row)


def get_customer_kyc_status(customer_id: str) -> str:
    """
    Return the latest KYC status string for a customer.
    Falls back to NOT_REQUESTED if there is no row.
    """
    try:
        conn = _connect()
        cur = conn.cursor()
        cur.execute(
            "SELECT status FROM kyc_applications "
            "WHERE customer_id = ? ORDER BY id DESC LIMIT 1",
            (str(customer_id).strip(),),
        )
        row = cur.fetchone()
        conn.close()
        if row:
            return row["status"] or KYC_NOT_REQUESTED
    except Exception:
        pass
    return KYC_NOT_REQUESTED


def get_kyc_by_customer_id(customer_id: str) -> Optional[Dict[str, Any]]:
    """Return the latest KYC row for a customer (or None)."""
    try:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM kyc_applications WHERE customer_id = ? "
            "ORDER BY id DESC LIMIT 1",
            (str(customer_id).strip(),),
        )
        row = cur.fetchone()
        conn.close()
        return _row_to_dict(row)
    except Exception:
        return None


def get_kyc_by_request_id(request_id: str) -> Optional[Dict[str, Any]]:
    """Return the KYC row for a specific request_id (or None)."""
    try:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM kyc_applications WHERE request_id = ?",
            (str(request_id).strip(),),
        )
        row = cur.fetchone()
        conn.close()
        return _row_to_dict(row)
    except Exception:
        return None


def get_latest_kyc_per_customer() -> List[Dict[str, Any]]:
    """Return one row per customer (their latest KYC request)."""
    try:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(
            """
            SELECT k.*
            FROM kyc_applications k
            INNER JOIN (
                SELECT customer_id, MAX(id) AS max_id
                FROM kyc_applications
                GROUP BY customer_id
            ) latest
              ON k.id = latest.max_id
            """
        )
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except Exception:
        return []


# ============================================================
# SUMMARY
# ============================================================

def get_kyc_summary() -> Dict[str, Any]:
    """
    Aggregate counts by status + totals.
    Useful for the admin dashboard KPI cards.
    """
    summary = {status: 0 for status in ALL_KYC_STATUSES}
    summary["TOTAL"] = 0

    try:
        conn = _connect()
        cur = conn.cursor()
        cur.execute(
            "SELECT status, COUNT(*) AS c FROM kyc_applications "
            "GROUP BY status"
        )
        for row in cur.fetchall():
            status = row["status"]
            count = int(row["c"])
            summary[status] = count
            summary["TOTAL"] += count
        conn.close()
    except Exception:
        pass

    return summary


# ============================================================
# ADMIN WORKFLOW
# ============================================================

def _transition(request_id: str,
                new_status: str,
                actor: Optional[str],
                note: Optional[str] = None) -> tuple:
    """Shared helper for status transitions."""
    row = get_kyc_by_request_id(request_id)
    if not row:
        return False, "KYC request not found."

    now = _now_iso()
    try:
        conn = _connect()
        cur = conn.cursor()
        cur.execute(
            "UPDATE kyc_applications SET status = ?, reviewed_at = ?, "
            "reviewed_by = ?, decision_note = COALESCE(?, decision_note), "
            "updated_at = ? WHERE request_id = ?",
            (new_status, now, actor, note, now, str(request_id).strip()),
        )
        conn.commit()
        conn.close()
    except Exception as exc:
        return False, f"DB update failed: {exc}"

    _log_audit(request_id, row["customer_id"],
               f"STATUS_{new_status}", actor, note)

    return True, f"KYC status updated to {new_status}."


def mark_under_review(request_id: str,
                      admin_id: Optional[str] = None,
                      note: Optional[str] = None) -> tuple:
    return _transition(request_id, KYC_UNDER_REVIEW, admin_id,
                       note or "Marked under review.")


def approve_kyc(request_id: str,
                admin_id: Optional[str] = None,
                note: Optional[str] = None) -> tuple:
    return _transition(request_id, KYC_VERIFIED, admin_id,
                       note or "KYC approved.")


def reject_kyc(request_id: str,
               admin_id: Optional[str] = None,
               note: Optional[str] = None) -> tuple:
    return _transition(request_id, KYC_REJECTED, admin_id,
                       note or "KYC rejected.")


# ============================================================
# AUDIT HISTORY
# ============================================================

def get_kyc_audit_history(request_id: str,
                          limit: int = 100) -> List[Dict[str, Any]]:
    """Return the audit trail for a KYC request."""
    try:
        conn = _connect()
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM kyc_audit_log WHERE request_id = ? "
            "ORDER BY id DESC LIMIT ?",
            (str(request_id).strip(), int(limit)),
        )
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except Exception:
        return []