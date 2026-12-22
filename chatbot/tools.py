"""
Tools the chatbot can call. Each tool:
  - gets the logged-in customer's ID from `ctx` (never from the model)
  - returns a small dict of data
"""

# ============================================================
# SAFE IMPORTS (defensive — prevent ImportError crashes)
# ============================================================

try:
    from database import (
        get_filtered_transactions,
        get_statistics,
        get_alerts_for_customer,
    )
except Exception:
    get_filtered_transactions = None
    get_statistics = None
    get_alerts_for_customer = None

try:
    from travel_mode import get_travel_mode
except Exception:
    get_travel_mode = None

try:
    from card_controls import get_card_state
except Exception:
    get_card_state = None

# ------------------------------------------------------------
# KYC — safe import with fallback
# ------------------------------------------------------------
KYC_NOT_REQUESTED = "NOT_REQUESTED"

try:
    from kyc_verification import get_customer_kyc_status
except ImportError:
    # Try to build a fallback using other available helpers
    try:
        from kyc_verification import (
            get_kyc_by_customer_id,
            KYC_NOT_REQUESTED as _KNR,
        )
        KYC_NOT_REQUESTED = _KNR

        def get_customer_kyc_status(customer_id):
            """Fallback: read latest KYC row for the customer."""
            try:
                row = get_kyc_by_customer_id(customer_id)
                if row:
                    return row.get("status", KYC_NOT_REQUESTED)
            except Exception:
                pass
            return KYC_NOT_REQUESTED
    except Exception:
        def get_customer_kyc_status(customer_id):
            """Fallback: no KYC module available."""
            return KYC_NOT_REQUESTED


# ============================================================
# HELPERS
# ============================================================

def _customer_id(ctx):
    cid = str((ctx or {}).get("customer_id", "")).strip()
    if not cid:
        raise PermissionError("No authenticated customer.")
    return cid


def _require(module_obj, name):
    if module_obj is None:
        raise RuntimeError(f"{name} module is unavailable.")
    return module_obj


# ============================================================
# TOOL FUNCTIONS
# ============================================================

def tool_get_recent_transactions(ctx, limit=5):
    """Return the caller's most recent transactions."""
    cid = _customer_id(ctx)

    if get_filtered_transactions is None:
        return {"error": "database module unavailable."}

    try:
        limit = max(1, min(int(limit), 20))
    except (TypeError, ValueError):
        limit = 5

    df = get_filtered_transactions(customer_id=cid, limit=limit)

    if df is None or df.empty:
        return {"transactions": []}

    cols = [
        "transaction_id", "amount", "location",
        "final_status", "combined_score", "transaction_time",
    ]
    avail = [c for c in cols if c in df.columns]
    return {"transactions": df[avail].astype(str).to_dict("records")}


def tool_explain_transaction(ctx, transaction_id):
    """Explain the verdict for one of the caller's transactions."""
    cid = _customer_id(ctx)

    if get_filtered_transactions is None:
        return {"error": "database module unavailable."}

    df = get_filtered_transactions(
        customer_id=cid, search=transaction_id, limit=1
    )

    if df is None or df.empty:
        return {"error": "Transaction not found on your account."}

    row = df.iloc[0]

    def _f(key, default=0.0):
        try:
            v = row.get(key, default)
            return float(v) if v is not None else default
        except (TypeError, ValueError):
            return default

    return {
        "transaction_id": str(row.get("transaction_id", "")),
        "amount": _f("amount"),
        "location": str(row.get("location", "")),
        "status": str(row.get("final_status", "")),
        "rule_score": _f("rule_score"),
        "ml_probability": _f("ml_probability"),
        "combined_score": _f("combined_score"),
        "time": str(row.get("transaction_time", "")),
    }


def tool_get_my_stats(ctx):
    """Return transaction counts for the caller."""
    cid = _customer_id(ctx)

    if get_statistics is None:
        return {"error": "database module unavailable."}

    return dict(get_statistics(customer_id=cid) or {})


def tool_get_travel_mode(ctx):
    """Return the caller's Travel Mode status."""
    cid = _customer_id(ctx)

    if get_travel_mode is None:
        return {"active": False, "note": "travel_mode module unavailable."}

    tm = get_travel_mode(cid)
    return dict(tm) if tm else {"active": False}


def tool_get_kyc_status(ctx):
    """Return the caller's KYC verification status."""
    cid = _customer_id(ctx)
    try:
        return {"kyc_status": get_customer_kyc_status(cid)}
    except Exception as exc:
        return {"kyc_status": KYC_NOT_REQUESTED, "note": str(exc)}


def tool_get_card_status(ctx):
    """Return the caller's card block status."""
    cid = _customer_id(ctx)

    if get_card_state is None:
        return {"error": "card_controls module unavailable."}

    return dict(get_card_state(cid) or {})


def tool_get_my_alerts(ctx, limit=5):
    """Return the caller's most recent alert dispatches."""
    cid = _customer_id(ctx)

    if get_alerts_for_customer is None:
        return {"error": "database module unavailable."}

    try:
        limit = max(1, min(int(limit), 20))
    except (TypeError, ValueError):
        limit = 5

    df = get_alerts_for_customer(cid, limit=limit)

    if df is None or df.empty:
        return {"alerts": []}

    return {"alerts": df.astype(str).to_dict("records")}


# ============================================================
# REGISTRY
# ============================================================

TOOLS = {
    "get_recent_transactions": {
        "fn": tool_get_recent_transactions,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_recent_transactions",
                "description": "Return the caller's most recent transactions.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 20,
                        }
                    },
                },
            },
        },
        "admin_only": False,
    },
    "explain_transaction": {
        "fn": tool_explain_transaction,
        "schema": {
            "type": "function",
            "function": {
                "name": "explain_transaction",
                "description": (
                    "Explain why one of the caller's transactions "
                    "was flagged or approved."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "transaction_id": {"type": "string"}
                    },
                    "required": ["transaction_id"],
                },
            },
        },
        "admin_only": False,
    },
    "get_my_stats": {
        "fn": tool_get_my_stats,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_my_stats",
                "description": (
                    "Return totals: transactions, fraud count, "
                    "legit count, alerts."
                ),
                "parameters": {"type": "object", "properties": {}},
            },
        },
        "admin_only": False,
    },
    "get_travel_mode": {
        "fn": tool_get_travel_mode,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_travel_mode",
                "description": "Return the caller's active Travel Mode, if any.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        "admin_only": False,
    },
    "get_kyc_status": {
        "fn": tool_get_kyc_status,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_kyc_status",
                "description": "Return the caller's KYC verification status.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        "admin_only": False,
    },
    "get_card_status": {
        "fn": tool_get_card_status,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_card_status",
                "description": "Return the caller's card block status and reason.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        "admin_only": False,
    },
    "get_my_alerts": {
        "fn": tool_get_my_alerts,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_my_alerts",
                "description": (
                    "Return the caller's most recent fraud alert dispatches."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 20,
                        }
                    },
                },
            },
        },
        "admin_only": False,
    },
}