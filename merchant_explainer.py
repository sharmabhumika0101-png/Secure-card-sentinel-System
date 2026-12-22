# ============================================================
# MERCHANT CATEGORY EXPLAINER
# ============================================================
# Produces a human-readable verdict on WHY a merchant
# transaction is flagged as FRAUD or considered SAFE.
# ============================================================

from config import (
    MERCHANT_CATEGORY_RULES,
    NEW_MERCHANT_SCORE,
    BLACKLISTED_MERCHANT_SCORE,
    MERCHANT_AMOUNT_DEVIATION_SUSPICIOUS,
    MERCHANT_AMOUNT_DEVIATION_HIGH,
)


# ============================================================
# SAFE DB WRAPPERS
# ============================================================

def _safe_is_blacklisted(merchant_name):
    try:
        from database import is_merchant_blacklisted
        return is_merchant_blacklisted(merchant_name)
    except Exception:
        return False


def _safe_get_customer_merchants(customer_id):
    try:
        from database import get_customer_merchants
        return get_customer_merchants(customer_id)
    except Exception:
        return set()


def _safe_get_merchant_stats(customer_id, merchant_name):
    try:
        from database import get_merchant_stats
        return get_merchant_stats(customer_id, merchant_name)
    except Exception:
        return None


# ============================================================
# LOOKUP MERCHANT RULE
# ============================================================

def get_merchant_rule(merchant_category):
    """
    Return the rule dict for a category, or the 'Other' rule.
    """
    category = str(merchant_category or "Other").strip()

    return MERCHANT_CATEGORY_RULES.get(
        category,
        MERCHANT_CATEGORY_RULES["Other"]
    )


# ============================================================
# BUILD THE FULL EXPLANATION
# ============================================================

def explain_merchant(transaction, customer_id):
    """
    Return a structured explanation of the merchant's
    fraud / safe verdict.

    Structure:
    {
        "merchant_name": str,
        "merchant_category": str,
        "risk_level": "LOW" | "MEDIUM" | "HIGH",
        "verdict": "FRAUD" | "REVIEW" | "SAFE",
        "score": int,                 # 0–100
        "reasons": [str, ...],        # WHY it was flagged
        "safe_reasons": [str, ...],   # WHY it is considered safe
        "category_reason": str,       # built-in category reason
        "category_safe_reason": str,  # built-in category safe reason
        "checks": [                   # line-by-line checklist
            {"check": str, "result": str, "flagged": bool},
            ...
        ]
    }
    """

    merchant_name = str(
        transaction.get("merchant_name", "") or ""
    ).strip()

    merchant_category = str(
        transaction.get("merchant_category", "Other") or "Other"
    ).strip()

    try:
        amount = float(transaction.get("amount", 0) or 0)
    except (TypeError, ValueError):
        amount = 0.0

    rule = get_merchant_rule(merchant_category)

    score = 0
    reasons = []
    safe_reasons = []
    checks = []

    # --------------------------------------------------------
    # 1. CATEGORY-BASED CHECK
    # --------------------------------------------------------

    risk_level = rule["risk_level"]
    category_score = rule["risk_score"]

    score += category_score

    checks.append({
        "check": f"Category: {merchant_category} "
                 f"(risk level = {risk_level})",
        "result": (
            f"⚠️ Flagged (+{category_score})"
            if category_score > 0
            else "✅ Safe (0)"
        ),
        "flagged": category_score > 0
    })

    if category_score > 0:
        reasons.append(
            f"{merchant_category} is a {risk_level}-risk category: "
            f"{rule['reason']}"
        )
    else:
        safe_reasons.append(
            f"{merchant_category} is a LOW-risk category: "
            f"{rule['safe_reason']}"
        )

    # --------------------------------------------------------
    # 2. BLACKLIST CHECK
    # --------------------------------------------------------

    is_blacklisted = False

    if merchant_name and _safe_is_blacklisted(merchant_name):
        is_blacklisted = True
        score += BLACKLISTED_MERCHANT_SCORE
        reasons.append(
            f"'{merchant_name}' is on the BLACKLIST "
            f"(+{BLACKLISTED_MERCHANT_SCORE})"
        )
        checks.append({
            "check": f"Merchant blacklist: {merchant_name}",
            "result": "⚠️ Blacklisted",
            "flagged": True
        })
    else:
        checks.append({
            "check": f"Merchant blacklist: {merchant_name or '—'}",
            "result": "✅ Not blacklisted",
            "flagged": False
        })
        if merchant_name:
            safe_reasons.append(
                f"'{merchant_name}' is not on any blacklist."
            )

    # --------------------------------------------------------
    # 3. FIRST-TIME MERCHANT CHECK
    # --------------------------------------------------------

    known_merchants = _safe_get_customer_merchants(customer_id)
    is_new_merchant = (
        merchant_name and merchant_name not in known_merchants
    )

    if is_new_merchant:
        score += NEW_MERCHANT_SCORE
        reasons.append(
            f"First transaction at '{merchant_name}' "
            f"(+{NEW_MERCHANT_SCORE})"
        )
        checks.append({
            "check": f"Known merchant: {merchant_name}",
            "result": "⚠️ First time seen",
            "flagged": True
        })
    else:
        if merchant_name:
            safe_reasons.append(
                f"Customer has used '{merchant_name}' before."
            )
        checks.append({
            "check": f"Known merchant: {merchant_name or '—'}",
            "result": "✅ Previously used",
            "flagged": False
        })

    # --------------------------------------------------------
    # 4. AMOUNT DEVIATION CHECK
    # --------------------------------------------------------

    if merchant_name:
        stats = _safe_get_merchant_stats(customer_id, merchant_name)

        if stats and float(stats.get("avg_amount", 0) or 0) > 0:
            avg = float(stats["avg_amount"])
            ratio = amount / avg if avg > 0 else 0

            if ratio >= MERCHANT_AMOUNT_DEVIATION_HIGH:
                score += 20
                reasons.append(
                    f"Amount is {ratio:.2f}× the customer's usual "
                    f"spend at this merchant (+20)"
                )
                checks.append({
                    "check": f"Amount vs usual at this merchant "
                             f"({ratio:.2f}×)",
                    "result": "⚠️ Unusually high",
                    "flagged": True
                })
            elif ratio >= MERCHANT_AMOUNT_DEVIATION_SUSPICIOUS:
                score += 10
                reasons.append(
                    f"Amount is {ratio:.2f}× the customer's usual "
                    f"spend at this merchant (+10)"
                )
                checks.append({
                    "check": f"Amount vs usual at this merchant "
                             f"({ratio:.2f}×)",
                    "result": "⚠️ Slightly high",
                    "flagged": True
                })
            else:
                safe_reasons.append(
                    f"Amount is consistent with the customer's "
                    f"usual spend at this merchant "
                    f"({ratio:.2f}×)."
                )
                checks.append({
                    "check": f"Amount vs usual at this merchant "
                             f"({ratio:.2f}×)",
                    "result": "✅ Normal",
                    "flagged": False
                })
        else:
            # No historical data for this merchant
            checks.append({
                "check": "Amount vs usual at this merchant",
                "result": "ℹ️ No history available",
                "flagged": False
            })

    # --------------------------------------------------------
    # CAP
    # --------------------------------------------------------

    score = min(score, 100)

    # --------------------------------------------------------
    # VERDICT
    # --------------------------------------------------------

    if is_blacklisted or score >= 60:
        verdict = "FRAUD"
    elif score >= 25:
        verdict = "REVIEW"
    else:
        verdict = "SAFE"

    # --------------------------------------------------------
    # FALLBACK EXPLANATIONS
    # --------------------------------------------------------

    if not reasons:
        reasons.append(
            "No merchant-related fraud signals were triggered."
        )

    if not safe_reasons:
        safe_reasons.append(
            "All merchant checks passed without issues."
        )

    return {
        "merchant_name": merchant_name,
        "merchant_category": merchant_category,
        "risk_level": risk_level,
        "verdict": verdict,
        "score": score,
        "reasons": reasons,
        "safe_reasons": safe_reasons,
        "category_reason": rule["reason"],
        "category_safe_reason": rule["safe_reason"],
        "checks": checks,
    }


# ============================================================
# FORMAT FOR DISPLAY (console / email / Streamlit)
# ============================================================

def format_merchant_explanation(explanation):
    """
    Return a nicely formatted multi-line string.
    Useful for console output and email bodies.
    """

    lines = []

    lines.append("=" * 60)
    lines.append("MERCHANT FRAUD EXPLANATION")
    lines.append("=" * 60)

    lines.append(f"Merchant         : {explanation['merchant_name'] or '—'}")
    lines.append(f"Category         : {explanation['merchant_category']}")
    lines.append(f"Category Risk    : {explanation['risk_level']}")
    lines.append(f"Merchant Score   : {explanation['score']}/100")
    lines.append(f"Verdict          : {explanation['verdict']}")
    lines.append("")

    # ---- Checklist ----
    lines.append("-" * 60)
    lines.append("CHECKLIST")
    lines.append("-" * 60)

    for c in explanation["checks"]:
        lines.append(f"  • {c['check']}")
        lines.append(f"      → {c['result']}")
    lines.append("")

    # ---- Why flagged ----
    lines.append("-" * 60)
    lines.append("WHY IT WAS FLAGGED")
    lines.append("-" * 60)

    for r in explanation["reasons"]:
        lines.append(f"  🔴 {r}")
    lines.append("")

    # ---- Why safe ----
    lines.append("-" * 60)
    lines.append("WHY IT IS CONSIDERED SAFE")
    lines.append("-" * 60)

    for r in explanation["safe_reasons"]:
        lines.append(f"  🟢 {r}")
    lines.append("")

    # ---- Category background ----
    lines.append("-" * 60)
    lines.append("CATEGORY BACKGROUND")
    lines.append("-" * 60)
    lines.append(f"  Fraud reason : {explanation['category_reason']}")
    lines.append(f"  Safe reason  : {explanation['category_safe_reason']}")
    lines.append("")

    return "\n".join(lines)