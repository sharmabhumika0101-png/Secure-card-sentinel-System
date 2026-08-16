# ============================================================
# CUSTOMER PROFILE
# ============================================================

import pandas as pd
import numpy as np


def load_transactions(csv_file):
    """
    Load the customer transaction CSV.
    """

    df = pd.read_csv(csv_file)

    df["transaction_time"] = pd.to_datetime(
        df["transaction_time"],
        format="%d-%m-%Y %H:%M",
        errors="coerce"
    )

    df["amount"] = pd.to_numeric(
        df["amount"],
        errors="coerce"
    )

    df["is_fraud"] = pd.to_numeric(
        df["is_fraud"],
        errors="coerce"
    ).fillna(0).astype(int)

    return df


def calculate_customer_profiles(df):
    """
    Calculate historical spending behaviour for each customer.

    Only legitimate transactions are used to create the baseline.
    """

    legitimate = df[df["is_fraud"] == 0].copy()

    if legitimate.empty:
        raise ValueError(
            "No legitimate transactions available to create customer profiles."
        )

    profile = legitimate.groupby("customer_id").agg(
        min_amount=("amount", "min"),
        avg_amount=("amount", "mean"),
        max_amount=("amount", "max"),
        median_amount=("amount", "median"),
        std_amount=("amount", "std"),
        transaction_count=("amount", "count")
    ).reset_index()

    profile["std_amount"] = profile["std_amount"].fillna(0)

    # Usual location
    location_profile = (
        legitimate
        .groupby("customer_id")["usual_location"]
        .agg(lambda x: x.mode().iloc[0] if not x.mode().empty else x.iloc[0])
        .reset_index()
    )

    location_profile = location_profile.rename(
        columns={"usual_location": "profile_location"}
    )

    profile = profile.merge(
        location_profile,
        on="customer_id",
        how="left"
    )

    # Customer normal hours
    hour_profile = legitimate.groupby("customer_id").agg(
        usual_start_hour=("usual_start_hour", "first"),
        usual_end_hour=("usual_end_hour", "first")
    ).reset_index()

    profile = profile.merge(
        hour_profile,
        on="customer_id",
        how="left"
    )

    return profile


def get_customer_profile(df, customer_id):
    """
    Return one customer's historical profile.
    """

    profiles = calculate_customer_profiles(df)

    result = profiles[
        profiles["customer_id"].astype(str) == str(customer_id)
    ]

    if result.empty:
        return None

    return result.iloc[0].to_dict()


def get_all_customer_profiles(df):
    """
    Return all customer profiles as a dictionary.
    """

    profiles = calculate_customer_profiles(df)

    return {
        str(row["customer_id"]): row.to_dict()
        for _, row in profiles.iterrows()
    }


def calculate_amount_features(amount, profile):
    """
    Calculate customer-specific amount ratios.
    """

    avg_amount = float(profile.get("avg_amount", 0) or 0)
    max_amount = float(profile.get("max_amount", 0) or 0)
    min_amount = float(profile.get("min_amount", 0) or 0)

    if avg_amount > 0:
        amount_ratio = amount / avg_amount
    else:
        amount_ratio = 0

    if max_amount > 0:
        max_amount_ratio = amount / max_amount
    else:
        max_amount_ratio = 0

    if min_amount > 0:
        min_amount_ratio = amount / min_amount
    else:
        min_amount_ratio = 0

    return {
        "amount_ratio": amount_ratio,
        "max_amount_ratio": max_amount_ratio,
        "min_amount_ratio": min_amount_ratio,
        "high_amount": int(amount > max_amount),
        "very_high_amount": int(amount > max_amount * 2)
    }