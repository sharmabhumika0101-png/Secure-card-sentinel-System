# ============================================================
# TEST CUSTOMER-SPECIFIC GMAIL FRAUD ALERT
# ============================================================

import sys
from pathlib import Path

# ============================================================
# ADD PROJECT ROOT TO PYTHON PATH
# ============================================================

PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parent.parent
)

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ============================================================
# IMPORT GMAIL ALERT
# ============================================================

from gmail_alert import send_fraud_alert


# ============================================================
# TEST TRANSACTION
# ============================================================

transaction = {

    "transaction_id":
        "TEST-EMAIL-001",

    "customer_id":
        "C001",

    "name":
        "Customer_01",

    "card_last4":
        "1001",

    "email":
        "bhumika05116@gmail.com",

    "amount":
        19534.10,

    "location":
        "New York",

    "transaction_time":
        "31-07-2026 11:08"

}


# ============================================================
# SEND TEST EMAIL
# ============================================================

print("=" * 60)
print("GMAIL FRAUD ALERT TEST")
print("=" * 60)

print(
    "Customer ID:",
    transaction["customer_id"]
)

print(
    "Customer Email:",
    transaction["email"]
)

print(
    "Amount:",
    transaction["amount"]
)

print(
    "Location:",
    transaction["location"]
)

print("=" * 60)


success, message = send_fraud_alert(
    transaction,
    92.50
)


# ============================================================
# RESULT
# ============================================================

if success:

    print()
    print("EMAIL SENT SUCCESSFULLY")
    print(message)

else:

    print()
    print("EMAIL FAILED")
    print(message)

print("=" * 60)