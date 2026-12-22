import pandas as pd

from merchant_explainer import (
    explain_merchant,
    format_merchant_explanation
)

# ------------------------------------------------------------
# TEST 1: SAFE transaction (Grocery, known merchant)
# ------------------------------------------------------------

safe_txn = {
    "customer_id": "C001",
    "amount": 500,
    "merchant_name": "BigBasket",
    "merchant_category": "Grocery",
}

print("\n" + "🧪 TEST 1 — Grocery / Known merchant".center(60))
print(
    format_merchant_explanation(
        explain_merchant(safe_txn, "C001")
    )
)

# ------------------------------------------------------------
# TEST 2: MEDIUM-RISK transaction (Electronics)
# ------------------------------------------------------------

medium_txn = {
    "customer_id": "C001",
    "amount": 30000,
    "merchant_name": "Croma",
    "merchant_category": "Electronics",
}

print("\n" + "🧪 TEST 2 — Electronics".center(60))
print(
    format_merchant_explanation(
        explain_merchant(medium_txn, "C001")
    )
)

# ------------------------------------------------------------
# TEST 3: HIGH-RISK transaction (Gambling, unknown merchant)
# ------------------------------------------------------------

fraud_txn = {
    "customer_id": "C001",
    "amount": 80000,
    "merchant_name": "BetFair",
    "merchant_category": "Gambling",
}

print("\n" + "🧪 TEST 3 — Gambling".center(60))
print(
    format_merchant_explanation(
        explain_merchant(fraud_txn, "C001")
    )
)