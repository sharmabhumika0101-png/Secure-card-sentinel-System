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


FEATURE_COLUMNS = [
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
    "max_amount"
]


def prepare_model_data(df):
    """
    Create ML features from historical transaction data.

    Customer profiles are based on legitimate transactions,
    preventing known fraud transactions from inflating
    the customer's normal spending range.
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

        analysis = analyze_transaction(
            transaction,
            profile,
            df
        )

        features = {
            "amount": float(row["amount"]),

            "amount_ratio": analysis["amount_ratio"],

            "max_amount_ratio": analysis["max_amount_ratio"],

            "high_amount": analysis["high_amount"],

            "very_high_amount": analysis["very_high_amount"],

            "location_mismatch": analysis["location_mismatch"],

            "unusual_hour": analysis["unusual_hour"],

            "velocity_count": analysis["velocity_count"],

            "rapid_transaction": analysis["rapid_transaction"],

            "transaction_hour": analysis["transaction_hour"],

            "min_amount": profile["min_amount"],

            "avg_amount": profile["avg_amount"],

            "max_amount": profile["max_amount"],

            "is_fraud": int(row["is_fraud"])
        }

        feature_rows.append(features)

    result = pd.DataFrame(feature_rows)

    return result


def train_model(df):
    """
    Train Random Forest.
    """

    model_data = prepare_model_data(df)

    if model_data.empty:
        raise ValueError(
            "Unable to create training data."
        )

    X = model_data[FEATURE_COLUMNS]

    y = model_data["is_fraud"]

    # Make sure both classes exist.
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

    model.fit(
        X_train,
        y_train
    )

    predictions = model.predict(X_test)

    print("\n==============================")
    print("RANDOM FOREST MODEL REPORT")
    print("==============================")

    print(
        classification_report(
            y_test,
            predictions,
            zero_division=0
        )
    )

    os.makedirs(
        os.path.dirname(MODEL_FILE),
        exist_ok=True
    )

    joblib.dump(
        model,
        MODEL_FILE
    )

    return model


def load_model():
    """
    Load saved Random Forest.
    """

    if not os.path.exists(MODEL_FILE):
        return None

    return joblib.load(MODEL_FILE)


def predict_transaction(
    model,
    transaction,
    profile,
    rule_result
):
    """
    Generate Random Forest probability.
    """

    features = {
        "amount": float(transaction["amount"]),

        "amount_ratio": rule_result["amount_ratio"],

        "max_amount_ratio": rule_result["max_amount_ratio"],

        "high_amount": rule_result["high_amount"],

        "very_high_amount": rule_result["very_high_amount"],

        "location_mismatch": rule_result["location_mismatch"],

        "unusual_hour": rule_result["unusual_hour"],

        "velocity_count": rule_result["velocity_count"],

        "rapid_transaction": rule_result["rapid_transaction"],

        "transaction_hour": rule_result["transaction_hour"],

        "min_amount": float(profile["min_amount"]),

        "avg_amount": float(profile["avg_amount"]),

        "max_amount": float(profile["max_amount"])
    }

    X = pd.DataFrame(
        [features],
        columns=FEATURE_COLUMNS
    )

    probability = float(
        model.predict_proba(X)[0][1]
    )

    prediction = int(
        probability >= 0.50
    )

    return {
        "ml_probability": probability * 100,
        "ml_prediction": prediction
    }