import sys
from pathlib import Path
from datetime import datetime

import pandas as pd


# ============================================================
# PROJECT ROOT
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ============================================================
# DATASET
# ============================================================

DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "customer_spending.csv"
)


# ============================================================
# LOAD DATA
# ============================================================

df = pd.read_csv(
    DATASET_PATH,
    encoding="utf-8-sig",
    dtype=str
)

df["amount"] = pd.to_numeric(
    df["amount"],
    errors="coerce"
)

df["transaction_time"] = pd.to_datetime(
    df["transaction_time"],
    format="%d-%m-%Y %H:%M",
    errors="coerce"
)

df["usual_start_hour"] = pd.to_numeric(
    df["usual_start_hour"],
    errors="coerce"
)

df["usual_end_hour"] = pd.to_numeric(
    df["usual_end_hour"],
    errors="coerce"
)


# ============================================================
# CUSTOMER PROFILE
# ============================================================

def create_customer_profile(customer_id):

    customer_data = df[
        df["customer_id"] == customer_id
    ].copy()

    if customer_data.empty:
        return None

    profile = {
        "customer_id": customer_id,

        "name": customer_data["name"].iloc[0],

        "phone": customer_data["phone"].iloc[0],

        "card_last4": customer_data["card_last4"].iloc[0],

        "usual_location": customer_data[
            "usual_location"
        ].mode().iloc[0],

        "average_amount": customer_data[
            "amount"
        ].mean(),

        "maximum_amount": customer_data[
            "amount"
        ].max(),

        "usual_start_hour": int(
            customer_data["usual_start_hour"].mode().iloc[0]
        ),

        "usual_end_hour": int(
            customer_data["usual_end_hour"].mode().iloc[0]
        ),

        "transaction_count": len(customer_data)
    }

    return profile


# ============================================================
# FRAUD DETECTION
# ============================================================

def detect_fraud(
    customer_id,
    amount,
    location,
    transaction_time,
    transaction_type="NORMAL"
):

    profile = create_customer_profile(customer_id)

    if profile is None:
        return {
            "decision": "UNKNOWN",
            "risk_score": 100,
            "reasons": ["Customer not found"]
        }

    risk_score = 0
    reasons = []

    # --------------------------------------------------------
    # 1. HIGH AMOUNT
    # --------------------------------------------------------

    average_amount = profile["average_amount"]

    if amount >= average_amount * 3:

        risk_score += 30

        reasons.append(
            "Transaction amount is more than 3x customer's average spending"
        )

    elif amount >= average_amount * 2:

        risk_score += 20

        reasons.append(
            "Transaction amount is more than 2x customer's average spending"
        )

    elif amount >= average_amount * 1.5:

        risk_score += 10

        reasons.append(
            "Transaction amount is significantly higher than normal"
        )


    # --------------------------------------------------------
    # 2. LOCATION MISMATCH
    # --------------------------------------------------------

    if location.strip().lower() != profile[
        "usual_location"
    ].strip().lower():

        risk_score += 25

        reasons.append(
            f"Transaction location ({location}) "
            f"differs from usual location "
            f"({profile['usual_location']})"
        )


    # --------------------------------------------------------
    # 3. UNUSUAL TRANSACTION TIME
    # --------------------------------------------------------

    transaction_hour = transaction_time.hour

    start_hour = profile["usual_start_hour"]
    end_hour = profile["usual_end_hour"]

    if start_hour <= end_hour:

        normal_time = (
            start_hour <= transaction_hour <= end_hour
        )

    else:

        normal_time = (
            transaction_hour >= start_hour
            or transaction_hour <= end_hour
        )

    if not normal_time:

        risk_score += 20

        reasons.append(
            "Transaction occurred outside customer's usual transaction hours"
        )


    # --------------------------------------------------------
    # 4. SUSPICIOUS TRANSACTION TYPE
    # --------------------------------------------------------

    if transaction_type.upper() in [
        "CASH_WITHDRAWAL",
        "INTERNATIONAL",
        "ONLINE_HIGH_RISK"
    ]:

        risk_score += 15

        reasons.append(
            f"Transaction type is potentially high risk: "
            f"{transaction_type}"
        )


    # --------------------------------------------------------
    # 5. VERY HIGH AMOUNT
    # --------------------------------------------------------

    if amount >= 10000:

        risk_score += 10

        reasons.append(
            "Transaction amount is very high"
        )


    # --------------------------------------------------------
    # LIMIT SCORE
    # --------------------------------------------------------

    risk_score = min(
        risk_score,
        100
    )


    # ========================================================
    # DECISION
    # ========================================================

    if risk_score <= 30:

        decision = "APPROVED"

    elif risk_score <= 70:

        decision = "SUSPICIOUS"

    else:

        decision = "BLOCKED"


    # --------------------------------------------------------
    # NO REASON = NORMAL
    # --------------------------------------------------------

    if not reasons:

        reasons.append(
            "Transaction matches customer's normal spending pattern"
        )


    return {
        "customer_id": customer_id,
        "customer_name": profile["name"],
        "phone": profile["phone"],
        "card_last4": profile["card_last4"],

        "average_amount": round(
            average_amount,
            2
        ),

        "risk_score": risk_score,

        "decision": decision,

        "reasons": reasons
    }


# ============================================================
# TEST TRANSACTIONS
# ============================================================

test_transactions = [

    {
        "customer_id": "C001",
        "amount": 500,
        "location": "Mumbai",
        "transaction_time": "14-08-2026 14:30",
        "transaction_type": "NORMAL"
    },

    {
        "customer_id": "C001",
        "amount": 15000,
        "location": "Delhi",
        "transaction_time": "14-08-2026 02:30",
        "transaction_type": "NORMAL"
    },

    {
        "customer_id": "C005",
        "amount": 8000,
        "location": "Mumbai",
        "transaction_time": "14-08-2026 12:00",
        "transaction_type": "NORMAL"
    }

]


# ============================================================
# RUN TESTS
# ============================================================

results = []

for transaction in test_transactions:

    transaction_time = datetime.strptime(
        transaction["transaction_time"],
        "%d-%m-%Y %H:%M"
    )

    result = detect_fraud(
        customer_id=transaction["customer_id"],
        amount=transaction["amount"],
        location=transaction["location"],
        transaction_time=transaction_time,
        transaction_type=transaction["transaction_type"]
    )

    result["transaction_amount"] = transaction["amount"]
    result["location"] = transaction["location"]
    result["transaction_time"] = transaction["transaction_time"]

    results.append(result)


# ============================================================
# DISPLAY RESULTS
# ============================================================

results_df = pd.DataFrame(results)

print("\n")
print("=" * 70)
print("          CREDIT CARD FRAUD DETECTION RESULTS")
print("=" * 70)

for result in results:

    print("\n" + "-" * 70)

    print(
        f"Customer       : {result['customer_id']}"
    )

    print(
        f"Name           : {result['customer_name']}"
    )

    print(
        f"Card           : ****{result['card_last4']}"
    )

    print(
        f"Amount         : ₹{result['transaction_amount']:,.2f}"
    )

    print(
        f"Location       : {result['location']}"
    )

    print(
        f"Average Spend  : ₹{result['average_amount']:,.2f}"
    )

    print(
        f"Risk Score     : {result['risk_score']}/100"
    )

    print(
        f"Decision       : {result['decision']}"
    )

    print("\nFraud Reasons:")

    for reason in result["reasons"]:

        print(
            f"  • {reason}"
        )


print("\n")
print("=" * 70)
print("SUMMARY")
print("=" * 70)

print(
    results_df[
        [
            "customer_id",
            "transaction_amount",
            "location",
            "risk_score",
            "decision"
        ]
    ].to_string(index=False)
)

print("=" * 70)