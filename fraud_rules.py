# ============================================================
# RULE-BASED FRAUD DETECTION
# ============================================================

from datetime import timedelta

from config import (
    AMOUNT_RATIO_NORMAL,
    AMOUNT_RATIO_SUSPICIOUS,
    AMOUNT_RATIO_HIGH,

    MAX_AMOUNT_RATIO_NORMAL,
    MAX_AMOUNT_RATIO_SUSPICIOUS,
    MAX_AMOUNT_RATIO_HIGH,

    HIGH_AMOUNT_MULTIPLIER,
    VERY_HIGH_AMOUNT_MULTIPLIER,

    LOCATION_MISMATCH_SCORE,
    UNUSUAL_HOUR_SCORE,

    VELOCITY_WINDOW_MINUTES,
    VELOCITY_WARNING_COUNT,
    VELOCITY_HIGH_COUNT,
    VELOCITY_WARNING_SCORE,
    VELOCITY_HIGH_SCORE,

    AMOUNT_NORMAL_SCORE,
    AMOUNT_SUSPICIOUS_SCORE,
    AMOUNT_HIGH_SCORE,
    AMOUNT_VERY_HIGH_SCORE
)


def is_hour_within_schedule(hour, start_hour, end_hour):
    """
    Supports normal schedules and overnight schedules.

    Example:
        08 -> 22
        18 -> 02
    """

    if start_hour is None or end_hour is None:
        return True

    start_hour = int(start_hour)
    end_hour = int(end_hour)
    hour = int(hour)

    # Normal schedule, e.g. 08 -> 22
    if start_hour <= end_hour:
        return start_hour <= hour <= end_hour

    # Overnight schedule, e.g. 18 -> 02
    return hour >= start_hour or hour <= end_hour


def calculate_velocity(
    historical_df,
    customer_id,
    transaction_time
):
    """
    Count previous transactions by the same customer
    during the velocity window.
    """

    if historical_df.empty:
        return 0

    start_time = transaction_time - timedelta(
        minutes=VELOCITY_WINDOW_MINUTES
    )

    customer_transactions = historical_df[
        historical_df["customer_id"].astype(str)
        == str(customer_id)
    ]

    previous_transactions = customer_transactions[
        (customer_transactions["transaction_time"] >= start_time)
        &
        (customer_transactions["transaction_time"] < transaction_time)
    ]

    return len(previous_transactions)


def calculate_amount_score(amount, profile):
    """
    Customer-specific amount scoring.
    """

    avg_amount = float(profile.get("avg_amount", 0) or 0)

    max_amount = float(profile.get("max_amount", 0) or 0)

    if avg_amount <= 0:
        return {
            "score": 0,
            "amount_ratio": 0,
            "max_amount_ratio": 0,
            "high_amount": 0,
            "very_high_amount": 0
        }

    amount_ratio = amount / avg_amount

    max_amount_ratio = (
        amount / max_amount
        if max_amount > 0
        else 0
    )

    high_amount = int(
        amount > max_amount * HIGH_AMOUNT_MULTIPLIER
    )

    very_high_amount = int(
        amount > max_amount * VERY_HIGH_AMOUNT_MULTIPLIER
    )

    # Very high amount gets highest score
    if (
        very_high_amount
        or amount_ratio >= AMOUNT_RATIO_HIGH
        or max_amount_ratio >= MAX_AMOUNT_RATIO_HIGH
    ):
        score = AMOUNT_VERY_HIGH_SCORE

    elif (
        high_amount
        or amount_ratio >= AMOUNT_RATIO_SUSPICIOUS
        or max_amount_ratio >= MAX_AMOUNT_RATIO_SUSPICIOUS
    ):
        score = AMOUNT_HIGH_SCORE

    elif (
        amount_ratio >= AMOUNT_RATIO_NORMAL
        or max_amount_ratio > MAX_AMOUNT_RATIO_NORMAL
    ):
        score = AMOUNT_SUSPICIOUS_SCORE

    else:
        score = AMOUNT_NORMAL_SCORE

    return {
        "score": score,
        "amount_ratio": amount_ratio,
        "max_amount_ratio": max_amount_ratio,
        "high_amount": high_amount,
        "very_high_amount": very_high_amount
    }


def calculate_location_score(
    transaction_location,
    usual_location
):
    """
    Compare current location with customer's usual location.
    """

    if not transaction_location or not usual_location:
        return {
            "score": 0,
            "location_mismatch": 0
        }

    mismatch = (
        str(transaction_location).strip().lower()
        != str(usual_location).strip().lower()
    )

    return {
        "score": LOCATION_MISMATCH_SCORE if mismatch else 0,
        "location_mismatch": int(mismatch)
    }


def calculate_time_score(
    transaction_time,
    usual_start_hour,
    usual_end_hour
):
    """
    Customer-specific unusual transaction time.
    """

    hour = transaction_time.hour

    normal = is_hour_within_schedule(
        hour,
        usual_start_hour,
        usual_end_hour
    )

    return {
        "score": 0 if normal else UNUSUAL_HOUR_SCORE,
        "unusual_hour": int(not normal),
        "transaction_hour": hour
    }


def calculate_velocity_score(velocity_count):
    """
    Calculate transaction velocity risk.
    """

    if velocity_count >= VELOCITY_HIGH_COUNT:
        return {
            "score": VELOCITY_HIGH_SCORE,
            "rapid_transaction": 1
        }

    if velocity_count >= VELOCITY_WARNING_COUNT:
        return {
            "score": VELOCITY_WARNING_SCORE,
            "rapid_transaction": 1
        }

    return {
        "score": 0,
        "rapid_transaction": 0
    }


def analyze_transaction(
    transaction,
    profile,
    historical_df
):
    """
    Complete rule-based analysis.
    """

    amount = float(transaction["amount"])

    transaction_time = transaction["transaction_time"]

    customer_id = transaction["customer_id"]

    # ------------------------------------------
    # AMOUNT
    # ------------------------------------------

    amount_result = calculate_amount_score(
        amount,
        profile
    )

    # ------------------------------------------
    # LOCATION
    # ------------------------------------------

    location_result = calculate_location_score(
        transaction.get("location"),
        profile.get("profile_location")
    )

    # ------------------------------------------
    # TIME
    # ------------------------------------------

    time_result = calculate_time_score(
        transaction_time,
        profile.get("usual_start_hour"),
        profile.get("usual_end_hour")
    )

    # ------------------------------------------
    # VELOCITY
    # ------------------------------------------

    velocity_count = calculate_velocity(
        historical_df,
        customer_id,
        transaction_time
    )

    velocity_result = calculate_velocity_score(
        velocity_count
    )

    # ------------------------------------------
    # TOTAL
    # ------------------------------------------

    rule_score = (
        amount_result["score"]
        + location_result["score"]
        + time_result["score"]
        + velocity_result["score"]
    )

    # Cap at 100
    rule_score = min(rule_score, 100)

    if rule_score > 70:
        rule_prediction = 1
        rule_status = "FRAUD"

    elif rule_score > 30:
        rule_prediction = 0
        rule_status = "REVIEW"

    else:
        rule_prediction = 0
        rule_status = "LEGITIMATE"

    return {
        "rule_score": rule_score,
        "rule_prediction": rule_prediction,
        "rule_status": rule_status,

        "amount_score": amount_result["score"],
        "amount_ratio": amount_result["amount_ratio"],
        "max_amount_ratio": amount_result["max_amount_ratio"],
        "high_amount": amount_result["high_amount"],
        "very_high_amount": amount_result["very_high_amount"],

        "location_score": location_result["score"],
        "location_mismatch": location_result["location_mismatch"],

        "time_score": time_result["score"],
        "unusual_hour": time_result["unusual_hour"],
        "transaction_hour": time_result["transaction_hour"],

        "velocity_count": velocity_count,
        "velocity_score": velocity_result["score"],
        "rapid_transaction": velocity_result["rapid_transaction"]
    }