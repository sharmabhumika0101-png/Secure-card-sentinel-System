# ============================================================
# RANDOM FOREST FRAUD MODEL
# ============================================================

import os
import joblib

import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split

from config import (
    MODEL_FILE,
    RANDOM_STATE,
    N_ESTIMATORS,
    MIN_SAMPLES_LEAF
)

from customer_profile import (
    calculate_customer_profiles
)

from fraud_rules import (
    analyze_transaction
)


# ============================================================
# FEATURE COLUMNS
# ============================================================

FEATURE_COLUMNS = [
    # Original
    "amount",
    "amount_ratio",
    "max_amount_ratio",
    "high_amount",
    "very_high_amount",
    "location_mismatch",
    "unusual_hour",
    "velocity_count",
    "rapid_transaction",
    "transaction_hour",
    "min_amount",
    "avg_amount",
    "max_amount",

    # Merchant / IP / GPS (new)
    "merchant_score",
    "ip_score",
    "gps_score",
    "vpn_detected",
    "impossible_travel",
]


# ============================================================
# SAFE VALUE HELPER
# ============================================================

def _safe_get(source, key, default=0.0):
    """
    Safely read a numeric value from a dict / Series.
    Returns `default` if missing or non-numeric.
    """
    if source is None:
        return default

    try:
        val = source.get(key, default)
    except AttributeError:
        return default

    if val is None:
        return default

    try:
        return float(val)
    except (TypeError, ValueError):
        return default


# ============================================================
# PREPARE MODEL DATA
# ============================================================

def prepare_model_data(df):
    """
    Create ML features from historical transaction data.

    Customer profiles are based on legitimate transactions,
    preventing known fraud transactions from inflating
    the customer's normal spending range.

    Merchant / IP / GPS columns are OPTIONAL.
    """

    df = df.copy()

    profiles = calculate_customer_profiles(df)

    profile_dict = {
        str(row["customer_id"]): row.to_dict()
        for _, row in profiles.iterrows()
    }

    feature_rows = []

    for _, row in df.iterrows():

        customer_id = str(row["customer_id"])

        profile = profile_dict.get(customer_id)

        if profile is None:
            continue

        transaction = row.to_dict()

        try:
            analysis = analyze_transaction(
                transaction,
                profile,
                df
            )
        except Exception:
            # Skip transactions that fail analysis
            continue

        features = {
            # Original
            "amount": _safe_get(row, "amount"),
            "amount_ratio": _safe_get(analysis, "amount_ratio"),
            "max_amount_ratio": _safe_get(analysis, "max_amount_ratio"),
            "high_amount": int(_safe_get(analysis, "high_amount")),
            "very_high_amount": int(_safe_get(analysis, "very_high_amount")),
            "location_mismatch": int(_safe_get(analysis, "location_mismatch")),
            "unusual_hour": int(_safe_get(analysis, "unusual_hour")),
            "velocity_count": int(_safe_get(analysis, "velocity_count")),
            "rapid_transaction": int(_safe_get(analysis, "rapid_transaction")),
            "transaction_hour": int(_safe_get(analysis, "transaction_hour")),
            "min_amount": _safe_get(profile, "min_amount"),
            "avg_amount": _safe_get(profile, "avg_amount"),
            "max_amount": _safe_get(profile, "max_amount"),

            # Merchant / IP / GPS
            "merchant_score": _safe_get(analysis, "merchant_score"),
            "ip_score": _safe_get(analysis, "ip_score"),
            "gps_score": _safe_get(analysis, "gps_score"),
            "vpn_detected": int(_safe_get(transaction, "vpn_detected")),
            "impossible_travel": int(_safe_get(analysis, "impossible_travel")),

            # Target
            "is_fraud": int(_safe_get(row, "is_fraud")),
        }

        feature_rows.append(features)

    result = pd.DataFrame(feature_rows)

    return result


# ============================================================
# TRAIN MODEL
# ============================================================

def train_model(df):
    """
    Train Random Forest.
    """

    model_data = prepare_model_data(df)

    if model_data.empty:
        raise ValueError("Unable to create training data.")

    X = model_data[FEATURE_COLUMNS]
    y = model_data["is_fraud"]

    if y.nunique() < 2:
        raise ValueError(
            "Training data must contain both legitimate and fraud transactions."
        )

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=RANDOM_STATE,
        stratify=y
    )

    model = RandomForestClassifier(
        n_estimators=N_ESTIMATORS,
        random_state=RANDOM_STATE,
        class_weight="balanced",
        min_samples_leaf=MIN_SAMPLES_LEAF,
        n_jobs=-1
    )

    model.fit(X_train, y_train)

    predictions = model.predict(X_test)

    print("\n==============================")
    print("RANDOM FOREST MODEL REPORT")
    print("==============================")
    print(classification_report(y_test, predictions, zero_division=0))

    os.makedirs(os.path.dirname(MODEL_FILE), exist_ok=True)
    joblib.dump(model, MODEL_FILE)

    return model


# ============================================================
# LOAD MODEL
# ============================================================

def load_model():
    """
    Load saved Random Forest.
    """

    if not os.path.exists(MODEL_FILE):
        return None

    try:
        model = joblib.load(MODEL_FILE)

        # ----------------------------------------------------
        # Validate feature count
        # ----------------------------------------------------
        n_expected = len(FEATURE_COLUMNS)
        n_model = getattr(model, "n_features_in_", None)

        if n_model is not None and n_model != n_expected:
            print(
                f"⚠️  Saved model has {n_model} features, "
                f"expected {n_expected}. Retraining required."
            )
            return None

        return model

    except Exception as exc:
        print(f"⚠️  Unable to load model: {exc}")
        return None


# ============================================================
# PREDICT TRANSACTION
# ============================================================

def predict_transaction(model, transaction, profile, rule_result):
    """
    Generate Random Forest probability.
    All optional fields degrade gracefully.
    """

    features = {
        # Original
        "amount": _safe_get(transaction, "amount"),
        "amount_ratio": _safe_get(rule_result, "amount_ratio"),
        "max_amount_ratio": _safe_get(rule_result, "max_amount_ratio"),
        "high_amount": int(_safe_get(rule_result, "high_amount")),
        "very_high_amount": int(_safe_get(rule_result, "very_high_amount")),
        "location_mismatch": int(_safe_get(rule_result, "location_mismatch")),
        "unusual_hour": int(_safe_get(rule_result, "unusual_hour")),
        "velocity_count": int(_safe_get(rule_result, "velocity_count")),
        "rapid_transaction": int(_safe_get(rule_result, "rapid_transaction")),
        "transaction_hour": int(_safe_get(rule_result, "transaction_hour")),
        "min_amount": _safe_get(profile, "min_amount"),
        "avg_amount": _safe_get(profile, "avg_amount"),
        "max_amount": _safe_get(profile, "max_amount"),

        # Merchant / IP / GPS
        "merchant_score": _safe_get(rule_result, "merchant_score"),
        "ip_score": _safe_get(rule_result, "ip_score"),
        "gps_score": _safe_get(rule_result, "gps_score"),
        "vpn_detected": int(_safe_get(transaction, "vpn_detected")),
        "impossible_travel": int(_safe_get(rule_result, "impossible_travel")),
    }

    X = pd.DataFrame([features], columns=FEATURE_COLUMNS)

    try:
        probability = float(model.predict_proba(X)[0][1])
    except Exception:
        probability = 0.0

    prediction = int(probability >= 0.50)

    return {
        "ml_probability": probability * 100,
        "ml_prediction": prediction
    }