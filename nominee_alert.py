# ============================================================
# NOMINEE ALERT DISPATCHER — per-category + verification filter
#
# Rules:
#   - Nominee must be VERIFIED (KYC approved by admin).
#   - MASTER toggle (alert_enabled) must be ON.
#   - Per-category preference must be enabled.
#   - Delivery order: highest percentage_share first.
# ============================================================

from gmail_alert import send_nominee_fraud_alert

from database import (
    get_nominees,
    get_nominee_alert_preferences,
    log_alert,
    VERIFICATION_VERIFIED,
)


def _send_single(nominee, transaction, combined_score,
                 fraud_reasons, authority_label,
                 alert_category="fraud"):
    nominee_email = str(
        nominee.get("nominee_email", "")
    ).strip()

    success, message = send_nominee_fraud_alert(
        transaction=transaction,
        combined_score=combined_score,
        nominee=nominee,
        fraud_reasons=fraud_reasons,
    )

    try:
        log_alert(
            transaction_id=str(
                transaction.get("transaction_id", "Unknown")
            ),
            recipient_email=nominee_email,
            recipient_type="NOMINEE",
            alert_type=str(alert_category).upper(),
            status="SENT" if success else "FAILED",
            message=message,
            nominee_id=int(nominee.get("id", 0)),
        )
    except Exception:
        pass

    return {
        "nominee_email": nominee_email,
        "nominee_id": int(nominee.get("id", 0)),
        "percentage_share": int(nominee.get("percentage_share", 0) or 0),
        "authority_label": authority_label,
        "alert_category": alert_category,
        "success": success,
        "message": message,
    }


def notify_nominees(
    transaction,
    combined_score,
    fraud_reasons=None,
    alert_category="fraud"
):
    customer_id = str(
        transaction.get("customer_id", "")
    ).strip()

    if not customer_id:
        return []

    nominees_df = get_nominees(customer_id)

    if nominees_df.empty:
        return []

    nominees = nominees_df.to_dict("records")

    nominees = sorted(
        nominees,
        key=lambda n: int(n.get("percentage_share", 0) or 0),
        reverse=True,
    )

    results = []

    for n in nominees:
        share = int(n.get("percentage_share", 0) or 0)
        nid = int(n.get("id", 0))
        nemail = str(n.get("nominee_email", ""))

        # ---- 1. Nominee must be VERIFIED ----
        v_status = str(
            n.get("verification_status", "")
        ).upper()
        if v_status != VERIFICATION_VERIFIED:
            results.append({
                "nominee_email": nemail,
                "nominee_id": nid,
                "percentage_share": share,
                "authority_label": f"{share}% authority",
                "alert_category": alert_category,
                "success": False,
                "skipped": True,
                "skipped_reason": "not_verified",
                "message": (
                    f"Nominee is not yet verified "
                    f"(status: {v_status or 'PENDING'})."
                ),
            })
            continue

        # ---- 2. Master switch ----
        if not bool(n.get("alert_enabled", 1)):
            results.append({
                "nominee_email": nemail,
                "nominee_id": nid,
                "percentage_share": share,
                "authority_label": f"{share}% authority",
                "alert_category": alert_category,
                "success": False,
                "skipped": True,
                "skipped_reason": "master_off",
                "message": "Master alert switch is OFF for this nominee.",
            })
            continue

        # ---- 3. Per-category preference ----
        prefs = get_nominee_alert_preferences(nid)
        if not prefs.get(alert_category, False):
            results.append({
                "nominee_email": nemail,
                "nominee_id": nid,
                "percentage_share": share,
                "authority_label": f"{share}% authority",
                "alert_category": alert_category,
                "success": False,
                "skipped": True,
                "skipped_reason": "category_off",
                "message": (
                    f"'{alert_category}' alerts are disabled for this nominee."
                ),
            })
            continue

        authority_label = f"{share}% authority"
        results.append(
            _send_single(
                n, transaction, combined_score, fraud_reasons,
                authority_label=authority_label,
                alert_category=alert_category,
            )
        )

    return results