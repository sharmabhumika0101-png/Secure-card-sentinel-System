# ============================================================
# RULE-BASED FRAUD DETECTION
# Amount + Location + Time + Velocity + Merchant + GPS
# + Travel Mode (strictly authorized location check)
# (IP / Network risk has been REMOVED)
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


# ============================================================
# SAFE IMPORTS (optional modules)
# ============================================================

try:
    from merchant_detector import calculate_merchant_score
except Exception:
    calculate_merchant_score = None

try:
    from gps_tracker import calculate_gps_score
except Exception:
    calculate_gps_score = None

# === TRAVEL MODE ===
try:
    from travel_mode import evaluate_travel_context
except Exception:
    def evaluate_travel_context(*args, **kwargs):
        return {
            "active": False, "destination": "", "start_date": None,
            "end_date": None, "within_window": False,
            "location_matches": False, "location_boost": 0.0, "reason": "",
        }


# ============================================================
# TIME HELPERS
# ============================================================

def is_hour_within_schedule(hour, start_hour, end_hour):
    if start_hour is None or end_hour is None:
        return True

    start_hour = int(start_hour)
    end_hour = int(end_hour)
    hour = int(hour)

    if start_hour <= end_hour:
        return start_hour <= hour <= end_hour

    return hour >= start_hour or hour <= end_hour


# ============================================================
# VELOCITY
# ============================================================

def calculate_velocity(historical_df, customer_id, transaction_time):
    if historical_df is None or historical_df.empty:
        return 0

    start_time = transaction_time - timedelta(
        minutes=VELOCITY_WINDOW_MINUTES
    )

    customer_transactions = historical_df[
        historical_df["customer_id"].astype(str) == str(customer_id)
    ]

    previous_transactions = customer_transactions[
        (customer_transactions["transaction_time"] >= start_time)
        &
        (customer_transactions["transaction_time"] < transaction_time)
    ]

    return len(previous_transactions)


# ============================================================
# AMOUNT SCORE
# ============================================================

def calculate_amount_score(amount, profile):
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
    max_amount_ratio = (amount / max_amount if max_amount > 0 else 0)

    high_amount = int(amount > max_amount * HIGH_AMOUNT_MULTIPLIER)
    very_high_amount = int(amount > max_amount * VERY_HIGH_AMOUNT_MULTIPLIER)

    if (very_high_amount
        or amount_ratio >= AMOUNT_RATIO_HIGH
        or max_amount_ratio >= MAX_AMOUNT_RATIO_HIGH):
        score = AMOUNT_VERY_HIGH_SCORE

    elif (high_amount
          or amount_ratio >= AMOUNT_RATIO_SUSPICIOUS
          or max_amount_ratio >= MAX_AMOUNT_RATIO_SUSPICIOUS):
        score = AMOUNT_HIGH_SCORE

    elif (amount_ratio >= AMOUNT_RATIO_NORMAL
          or max_amount_ratio > MAX_AMOUNT_RATIO_NORMAL):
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


# ============================================================
# LOCATION SCORE
# ============================================================

def calculate_location_score(transaction_location, usual_location):
    if not transaction_location or not usual_location:
        return {"score": 0, "location_mismatch": 0}

    mismatch = (
        str(transaction_location).strip().lower()
        != str(usual_location).strip().lower()
    )

    return {
        "score": LOCATION_MISMATCH_SCORE if mismatch else 0,
        "location_mismatch": int(mismatch)
    }


# ============================================================
# TIME SCORE
# ============================================================

def calculate_time_score(transaction_time, usual_start_hour, usual_end_hour):
    hour = transaction_time.hour
    normal = is_hour_within_schedule(hour, usual_start_hour, usual_end_hour)

    return {
        "score": 0 if normal else UNUSUAL_HOUR_SCORE,
        "unusual_hour": int(not normal),
        "transaction_hour": hour
    }


# ============================================================
# VELOCITY SCORE
# ============================================================

def calculate_velocity_score(velocity_count):
    if velocity_count >= VELOCITY_HIGH_COUNT:
        return {"score": VELOCITY_HIGH_SCORE, "rapid_transaction": 1}

    if velocity_count >= VELOCITY_WARNING_COUNT:
        return {"score": VELOCITY_WARNING_SCORE, "rapid_transaction": 1}

    return {"score": 0, "rapid_transaction": 0}


# ============================================================
# MERCHANT SCORE WRAPPER
# ============================================================

def _safe_merchant_score(transaction, customer_id, historical_df):
    neutral = {
        "merchant_score": 0,
        "merchant_reasons": [],
        "merchant_name": str(transaction.get("merchant_name", "") or ""),
        "merchant_category": str(transaction.get("merchant_category", "") or ""),
        "is_new_merchant": False
    }

    if calculate_merchant_score is None:
        return neutral

    try:
        result = calculate_merchant_score(transaction, customer_id, historical_df)
        for key, default in neutral.items():
            result.setdefault(key, default)
        return result
    except Exception:
        return neutral


# ============================================================
# GPS SCORE WRAPPER
# ============================================================

def _safe_gps_score(transaction, customer_id, profile):
    neutral = {
        "gps_score": 0,
        "gps_reasons": [],
        "latitude": transaction.get("latitude"),
        "longitude": transaction.get("longitude"),
        "distance_from_usual_km": None,
        "distance_from_last_km": None,
        "impossible_travel": False
    }

    if calculate_gps_score is None:
        return neutral

    try:
        result = calculate_gps_score(transaction, customer_id, profile)
        for key, default in neutral.items():
            result.setdefault(key, default)
        return result
    except Exception:
        return neutral


# ============================================================
# MAIN ANALYSIS
# ============================================================

def analyze_transaction(transaction, profile, historical_df):
    """
    Complete rule-based analysis.
    """
    amount = float(transaction.get("amount", 0) or 0)
    transaction_time = transaction.get("transaction_time")
    customer_id = str(transaction.get("customer_id", "") or "")

    # ========================================================
    # TRAVEL MODE VALIDATION
    # ========================================================
    travel_context = evaluate_travel_context(
        customer_id=customer_id,
        transaction_location=transaction.get("location", ""),
        transaction_time=transaction_time,
    )

    travel_mode_active = bool(travel_context.get("active", False))
    within_window = bool(travel_context.get("within_window", False))
    location_matches = bool(travel_context.get("location_matches", False))
    
    # Authorized ONLY if Travel Mode is ON, dates match, and destination matches
    travel_location_authorized = travel_mode_active and within_window and location_matches
    
    travel_mode_reason = travel_context.get("reason", "") if travel_mode_active else ""

    # ========================================================
    # AMOUNT
    # ========================================================
    amount_result = calculate_amount_score(amount, profile)

    # ========================================================
    # LOCATION
    # ========================================================
    location_result = calculate_location_score(
        transaction.get("location"), 
        profile.get("profile_location")
    )
    location_score = float(location_result["score"])
    location_mismatch = int(location_result["location_mismatch"])

    # Exclude location mismatch if authorized.
    if travel_location_authorized:
        location_score = 0.0
        location_mismatch = 0

    # ========================================================
    # TIME / VELOCITY / MERCHANT / GPS
    # ========================================================
    time_result = calculate_time_score(
        transaction_time, 
        profile.get("usual_start_hour"), 
        profile.get("usual_end_hour")
    )
    
    velocity_count = calculate_velocity(historical_df, customer_id, transaction_time)
    velocity_result = calculate_velocity_score(velocity_count)

    merchant_result = _safe_merchant_score(transaction, customer_id, historical_df)
    gps_result = _safe_gps_score(transaction, customer_id, profile)

    # ========================================================
    # TOTAL RULE SCORE (IP Risk Removed)
    # ========================================================
    rule_score = (
        amount_result["score"]
        + location_score
        + time_result["score"]
        + velocity_result["score"]
        + float(merchant_result.get("merchant_score", 0) or 0)
        + float(gps_result.get("gps_score", 0) or 0)
    )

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
        # Overall
        "rule_score": rule_score,
        "rule_prediction": rule_prediction,
        "rule_status": rule_status,

        # Amount
        "amount_score": amount_result["score"],
        "amount_ratio": amount_result["amount_ratio"],
        "max_amount_ratio": amount_result["max_amount_ratio"],
        "high_amount": amount_result["high_amount"],
        "very_high_amount": amount_result["very_high_amount"],

        # Location (post-Travel-Mode adjustment)
        "location_score": location_score,
        "location_mismatch": location_mismatch,

        # Time
        "time_score": time_result["score"],
        "unusual_hour": time_result["unusual_hour"],
        "transaction_hour": time_result["transaction_hour"],

        # Velocity
        "velocity_count": velocity_count,
        "velocity_score": velocity_result["score"],
        "rapid_transaction": velocity_result["rapid_transaction"],

        # Merchant
        "merchant_score": merchant_result.get("merchant_score", 0),
        "merchant_reasons": merchant_result.get("merchant_reasons", []),
        "merchant_name": merchant_result.get("merchant_name", ""),
        "merchant_category": merchant_result.get("merchant_category", ""),
        "is_new_merchant": merchant_result.get("is_new_merchant", False),

        # GPS
        "gps_score": gps_result.get("gps_score", 0),
        "gps_reasons": gps_result.get("gps_reasons", []),
        "latitude": gps_result.get("latitude"),
        "longitude": gps_result.get("longitude"),
        "distance_from_usual_km": gps_result.get("distance_from_usual_km"),
        "distance_from_last_km": gps_result.get("distance_from_last_km"),
        "impossible_travel": gps_result.get("impossible_travel", False),

        # Travel Mode
        "travel_mode_active": travel_mode_active,
        "travel_location_authorized": travel_location_authorized,
        "travel_mode_reason": travel_mode_reason,
    }