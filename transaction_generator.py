# ============================================================
# AUTOMATIC TRANSACTION GENERATOR
# CUSTOMER-SPECIFIC GMAIL ALERT SUPPORT
# ============================================================

import random
import uuid

import numpy as np
import pandas as pd

from config import (
    GENERATOR_FRAUD_RATE,
    GENERATOR_AMOUNT_STD_RATIO
)


# ============================================================
# GENERATE TRANSACTION
# ============================================================

def generate_transaction(
    df,
    profiles
):
    """
    Generate a new transaction.

    Each generated transaction contains the customer's
    email address from customer_spending.csv.

    The email is selected according to customer_id so
    Gmail alerts go to the correct customer's email.
    """

    # ========================================================
    # VALIDATE PROFILES
    # ========================================================

    if not profiles:
        raise ValueError(
            "No customer profiles available."
        )

    # ========================================================
    # CHECK REQUIRED COLUMNS
    # ========================================================

    required_columns = [
        "customer_id",
        "name",
        "card_last4",
        "phone",
        "email",
        "transaction_time"
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            "Missing required columns in CSV: "
            + ", ".join(missing_columns)
        )

    # ========================================================
    # SELECT CUSTOMER
    # ========================================================

    customer_id = random.choice(
        list(profiles.keys())
    )

    customer_id = str(customer_id)

    profile = profiles[customer_id]

    # ========================================================
    # FIND CUSTOMER
    # ========================================================

    customer_rows = df[
        df["customer_id"].astype(str).str.strip()
        == customer_id.strip()
    ]

    if customer_rows.empty:
        raise ValueError(
            f"Customer {customer_id} not found in dataset."
        )

    # Use first customer record
    customer = customer_rows.iloc[0]

    # ========================================================
    # GET CUSTOMER EMAIL
    # ========================================================

    customer_email = str(
        customer["email"]
    ).strip()

    if (
        not customer_email
        or customer_email.lower() == "nan"
    ):
        raise ValueError(
            f"No email address found for customer "
            f"{customer_id}."
        )

    # ========================================================
    # DECIDE NORMAL OR FRAUD
    # ========================================================

    generate_fraud = (
        random.random()
        < GENERATOR_FRAUD_RATE
    )

    # ========================================================
    # NORMAL TRANSACTION
    # ========================================================

    if not generate_fraud:

        # ----------------------------------------------------
        # AMOUNT
        # ----------------------------------------------------

        avg_amount = float(
            profile["avg_amount"]
        )

        std_amount = float(
            profile.get(
                "std_amount",
                0
            )
        )

        if std_amount <= 0:

            std_amount = (
                avg_amount
                * GENERATOR_AMOUNT_STD_RATIO
            )

        amount = np.random.normal(
            avg_amount,
            std_amount
        )

        # ----------------------------------------------------
        # PREVENT NEGATIVE AMOUNT
        # ----------------------------------------------------

        amount = max(
            1,
            amount
        )

        # ----------------------------------------------------
        # LIMIT NORMAL AMOUNT
        # ----------------------------------------------------

        max_amount = float(
            profile["max_amount"]
        )

        amount = min(
            amount,
            max_amount * 1.10
        )

        # ----------------------------------------------------
        # NORMAL LOCATION
        # ----------------------------------------------------

        location = str(
            profile["profile_location"]
        )

        # ----------------------------------------------------
        # NORMAL HOURS
        # ----------------------------------------------------

        start_hour = int(
            profile["usual_start_hour"]
        )

        end_hour = int(
            profile["usual_end_hour"]
        )

        if start_hour <= end_hour:

            hour = random.randint(
                start_hour,
                end_hour
            )

        else:

            possible_hours = (
                list(
                    range(
                        start_hour,
                        24
                    )
                )
                +
                list(
                    range(
                        0,
                        end_hour + 1
                    )
                )
            )

            hour = random.choice(
                possible_hours
            )

    # ========================================================
    # FRAUD TRANSACTION
    # ========================================================

    else:

        # ----------------------------------------------------
        # CUSTOMER AMOUNTS
        # ----------------------------------------------------

        max_amount = float(
            profile["max_amount"]
        )

        avg_amount = float(
            profile["avg_amount"]
        )

        # ----------------------------------------------------
        # HIGH FRAUD AMOUNT
        # ----------------------------------------------------

        amount = max(
            max_amount * random.uniform(
                1.5,
                3.5
            ),
            avg_amount * 2.5
        )

        # ----------------------------------------------------
        # FRAUD LOCATIONS
        # ----------------------------------------------------

        fraud_locations = [
            "New York",
            "London",
            "Dubai",
            "Singapore"
        ]

        normal_location = str(
            profile["profile_location"]
        )

        possible_fraud_locations = [
            location_name
            for location_name in fraud_locations
            if location_name != normal_location
        ]

        if possible_fraud_locations:

            location = random.choice(
                possible_fraud_locations
            )

        else:

            location = random.choice(
                fraud_locations
            )

        # ----------------------------------------------------
        # CUSTOMER NORMAL HOURS
        # ----------------------------------------------------

        start_hour = int(
            profile["usual_start_hour"]
        )

        end_hour = int(
            profile["usual_end_hour"]
        )

        if start_hour <= end_hour:

            normal_hours = set(
                range(
                    start_hour,
                    end_hour + 1
                )
            )

        else:

            normal_hours = set(
                list(
                    range(
                        start_hour,
                        24
                    )
                )
                +
                list(
                    range(
                        0,
                        end_hour + 1
                    )
                )
            )

        # ----------------------------------------------------
        # UNUSUAL HOUR
        # ----------------------------------------------------

        unusual_hours = [
            h
            for h in range(24)
            if h not in normal_hours
        ]

        if unusual_hours:

            hour = random.choice(
                unusual_hours
            )

        else:

            hour = random.choice(
                list(range(0, 6))
            )

    # ========================================================
    # GENERATE DATE / TIME
    # ========================================================

    latest_date = pd.to_datetime(
        df["transaction_time"],
        errors="coerce"
    ).max()

    if pd.isna(latest_date):

        latest_date = pd.Timestamp.now()

    generated_date = (
        latest_date
        +
        pd.Timedelta(
            minutes=random.randint(
                1,
                120
            )
        )
    )

    generated_date = generated_date.replace(
        hour=hour,
        minute=random.randint(
            0,
            59
        ),
        second=0,
        microsecond=0
    )

    # ========================================================
    # TRANSACTION ID
    # ========================================================

    transaction_id = (
        "TX"
        +
        generated_date.strftime(
            "%Y%m%d%H%M"
        )
        +
        uuid.uuid4().hex[:8].upper()
    )

    # ========================================================
    # CREATE TRANSACTION
    # ========================================================

    transaction = {

        # ----------------------------------------------------
        # TRANSACTION INFORMATION
        # ----------------------------------------------------

        "transaction_id":
            transaction_id,

        "transaction_type":
            "AUTO_GENERATED",

        "transaction_time":
            generated_date,

        # ----------------------------------------------------
        # CUSTOMER INFORMATION
        # ----------------------------------------------------

        "customer_id":
            customer_id,

        "name":
            str(
                customer["name"]
            ),

        "card_last4":
            str(
                customer["card_last4"]
            ),

        "phone":
            str(
                customer["phone"]
            ),

        # ----------------------------------------------------
        # CUSTOMER-SPECIFIC EMAIL
        # ----------------------------------------------------

        "email":
            customer_email,

        # ----------------------------------------------------
        # CUSTOMER PROFILE
        # ----------------------------------------------------

        "usual_location":
            str(
                profile["profile_location"]
            ),

        # ----------------------------------------------------
        # TRANSACTION DETAILS
        # ----------------------------------------------------

        "amount":
            round(
                float(amount),
                2
            ),

        "location":
            str(location),

        # ----------------------------------------------------
        # UNKNOWN AT GENERATION TIME
        # ----------------------------------------------------

        "is_fraud":
            0
    }

    # ========================================================
    # RETURN TRANSACTION
    # ========================================================

    return transaction