# ============================================================
# CUSTOMER PROFILE
# ============================================================

import pandas as pd
import numpy as np


def load_transactions(csv_file):
    """
    Load the customer transaction CSV.

    All new columns (merchant_name, merchant_category,
    ip_address, latitude, longitude, card_number, card_expiry,
    card_cvv, card_type) are OPTIONAL.
    """

    df = pd.read_csv(csv_file)

    # --------------------------------------------------------
    # REQUIRED PARSING
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # OPTIONAL: GPS COLUMNS
    # --------------------------------------------------------

    for col in ("latitude", "longitude",
                "usual_latitude", "usual_longitude"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # --------------------------------------------------------
    # OPTIONAL: MERCHANT / IP COLUMNS
    # --------------------------------------------------------

    for col in ("merchant_name", "merchant_category", "ip_address"):
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
            df[col] = df[col].replace({"nan": "", "None": "", "null": ""})

    # --------------------------------------------------------
    # OPTIONAL: CARD COLUMNS (new)
    # --------------------------------------------------------

    for col in ("card_number", "card_expiry", "card_cvv", "card_type"):
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
            df[col] = df[col].replace({"nan": "", "None": "", "null": ""})

    return df


def calculate_customer_profiles(df):
    """
    Calculate historical spending behaviour for each customer.

    Only legitimate transactions are used to create the baseline.
    All new columns (merchant / IP / GPS / card) are handled OPTIONALLY.
    """

    legitimate = df[df["is_fraud"] == 0].copy()

    if legitimate.empty:
        raise ValueError(
            "No legitimate transactions available to create customer profiles."
        )

    # --------------------------------------------------------
    # BASE PROFILE (AMOUNT)
    # --------------------------------------------------------

    profile = legitimate.groupby("customer_id").agg(
        min_amount=("amount", "min"),
        avg_amount=("amount", "mean"),
        max_amount=("amount", "max"),
        median_amount=("amount", "median"),
        std_amount=("amount", "std"),
        transaction_count=("amount", "count")
    ).reset_index()

    profile["std_amount"] = profile["std_amount"].fillna(0)

    # --------------------------------------------------------
    # STATIC CUSTOMER DETAILS (name / email / phone / card info)
    # Take the LATEST row per customer as source of truth.
    # --------------------------------------------------------

    static_cols = [
        "name", "email", "phone", "card_last4",
        "card_number", "card_expiry", "card_cvv", "card_type",
    ]

    available_static = [c for c in static_cols if c in legitimate.columns]

    if available_static:
        # Sort by time descending so "first" = latest row
        static_df = (
            legitimate
            .sort_values("transaction_time", ascending=False)
            .groupby("customer_id")[available_static]
            .first()
            .reset_index()
        )
        profile = profile.merge(static_df, on="customer_id", how="left")

    # --------------------------------------------------------
    # USUAL LOCATION
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # CUSTOMER NORMAL HOURS
    # --------------------------------------------------------

    hour_profile = legitimate.groupby("customer_id").agg(
        usual_start_hour=("usual_start_hour", "first"),
        usual_end_hour=("usual_end_hour", "first")
    ).reset_index()

    profile = profile.merge(
        hour_profile,
        on="customer_id",
        how="left"
    )

    # --------------------------------------------------------
    # USUAL GPS (OPTIONAL)
    # --------------------------------------------------------

    has_gps = (
        "latitude" in legitimate.columns
        and "longitude" in legitimate.columns
    )

    if has_gps:

        gps_source = legitimate.dropna(
            subset=["latitude", "longitude"]
        )

        if not gps_source.empty:

            gps_profile = (
                gps_source
                .groupby("customer_id")
                .agg(
                    usual_latitude=("latitude", "median"),
                    usual_longitude=("longitude", "median")
                )
                .reset_index()
            )

            profile = profile.merge(
                gps_profile,
                on="customer_id",
                how="left"
            )

    if "usual_latitude" not in profile.columns:
        profile["usual_latitude"] = None

    if "usual_longitude" not in profile.columns:
        profile["usual_longitude"] = None

    # --------------------------------------------------------
    # USUAL MERCHANTS (OPTIONAL)
    # --------------------------------------------------------

    if "merchant_name" in legitimate.columns:

        merchant_profile = (
            legitimate
            .loc[legitimate["merchant_name"] != ""]
            .groupby("customer_id")["merchant_name"]
            .apply(lambda s: list(s.value_counts().index[:10]))
            .reset_index()
            .rename(columns={"merchant_name": "usual_merchants"})
        )

        profile = profile.merge(
            merchant_profile,
            on="customer_id",
            how="left"
        )

    if "usual_merchants" not in profile.columns:
        profile["usual_merchants"] = [[] for _ in range(len(profile))]

    profile["usual_merchants"] = profile["usual_merchants"].apply(
        lambda v: v if isinstance(v, list) else []
    )

    # --------------------------------------------------------
    # KNOWN IP ADDRESSES (OPTIONAL)
    # --------------------------------------------------------

    if "ip_address" in legitimate.columns:

        ip_profile = (
            legitimate
            .loc[legitimate["ip_address"] != ""]
            .groupby("customer_id")["ip_address"]
            .apply(lambda s: set(s.unique()))
            .reset_index()
            .rename(columns={"ip_address": "known_ips"})
        )

        profile = profile.merge(
            ip_profile,
            on="customer_id",
            how="left"
        )

    if "known_ips" not in profile.columns:
        profile["known_ips"] = [set() for _ in range(len(profile))]

    profile["known_ips"] = profile["known_ips"].apply(
        lambda v: v if isinstance(v, set) else set()
    )

    # --------------------------------------------------------
    # SAFETY NET: ensure card fields exist even if CSV lacked them
    # --------------------------------------------------------

    for col in ("name", "email", "phone", "card_last4",
                "card_number", "card_expiry", "card_cvv", "card_type"):
        if col not in profile.columns:
            profile[col] = ""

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