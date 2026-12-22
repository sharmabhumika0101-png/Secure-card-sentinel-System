# ============================================================
# CREDIT CARD FRAUD DETECTION
# RANDOM FOREST EVALUATION
# ============================================================

import sys
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.ensemble import RandomForestClassifier

from sklearn.model_selection import train_test_split

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    classification_report,
    ConfusionMatrixDisplay
)


# ============================================================
# PROJECT ROOT
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ============================================================
# DATASET PATH
# ============================================================

DATA_PATH = PROJECT_ROOT / "data" / "customer_spending.csv"

TARGET = "is_fraud"


# ============================================================
# LOAD DATASET
# ============================================================

print("=" * 60)
print("RANDOM FOREST MODEL EVALUATION")
print("=" * 60)

print("\nLoading dataset...")

df = pd.read_csv(DATA_PATH)

print("Dataset shape:", df.shape)

print("\nColumns:")
print(df.columns.tolist())


# ============================================================
# CHECK TARGET
# ============================================================

if TARGET not in df.columns:

    print(f"\nERROR: '{TARGET}' column was not found.")

    sys.exit()


# ============================================================
# BASIC CLEANING
# ============================================================

df = df.copy()

# Remove rows where target is missing
df = df.dropna(subset=[TARGET])


# ============================================================
# CONVERT DATA TYPES
# ============================================================

df["amount"] = pd.to_numeric(
    df["amount"],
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

df["transaction_time"] = pd.to_datetime(
    df["transaction_time"],
    errors="coerce",
    dayfirst=True
)


# Remove invalid rows
df = df.dropna(
    subset=[
        "amount",
        "transaction_time",
        "usual_start_hour",
        "usual_end_hour"
    ]
)


# ============================================================
# FEATURE ENGINEERING
# ============================================================

# ------------------------------------------------------------
# 1. Transaction hour
# ------------------------------------------------------------

df["transaction_hour"] = (
    df["transaction_time"].dt.hour
)


# ------------------------------------------------------------
# 2. Location mismatch
# ------------------------------------------------------------

df["location_mismatch"] = (
    df["location"].astype(str).str.strip().str.lower()
    !=
    df["usual_location"].astype(str).str.strip().str.lower()
).astype(int)


# ------------------------------------------------------------
# 3. Amount ratio
#
# Uses the customer's historical average amount.
# ------------------------------------------------------------

if "avg_amount" in df.columns:

    df["avg_amount"] = pd.to_numeric(
        df["avg_amount"],
        errors="coerce"
    )

    df["amount_ratio"] = (
        df["amount"] /
        df["avg_amount"].replace(0, 1)
    )

else:

    # Fallback if avg_amount is unavailable
    customer_average = (
        df.groupby("customer_id")["amount"]
        .transform("mean")
    )

    df["amount_ratio"] = (
        df["amount"] /
        customer_average.replace(0, 1)
    )


# ------------------------------------------------------------
# 4. Unusual transaction time
# ------------------------------------------------------------

df["unusual_hour"] = (
    (df["transaction_hour"] < df["usual_start_hour"])
    |
    (df["transaction_hour"] > df["usual_end_hour"])
).astype(int)


# ============================================================
# FEATURES USED BY RANDOM FOREST
# ============================================================

FEATURES = [
    "amount",
    "location",
    "transaction_hour",
    "amount_ratio",
    "location_mismatch",
    "unusual_hour"
]


print("\nFeatures used by Random Forest:")

for feature in FEATURES:
    print(" -", feature)


# ============================================================
# CREATE X AND y
# ============================================================

X = df[FEATURES].copy()

y = df[TARGET].astype(int)


# ============================================================
# TARGET DISTRIBUTION
# ============================================================

print("\nTarget distribution:")

print(
    y.value_counts()
)


print("\nTarget percentages:")

print(
    (y.value_counts(normalize=True) * 100).round(2)
)


# ============================================================
# IDENTIFY FEATURE TYPES
# ============================================================

NUMERIC_FEATURES = [
    "amount",
    "transaction_hour",
    "amount_ratio",
    "location_mismatch",
    "unusual_hour"
]

CATEGORICAL_FEATURES = [
    "location"
]


# ============================================================
# PREPROCESSOR
# ============================================================

preprocessor = ColumnTransformer(
    transformers=[

        (
            "categorical",
            OneHotEncoder(
                handle_unknown="ignore"
            ),
            CATEGORICAL_FEATURES
        ),

        (
            "numeric",
            "passthrough",
            NUMERIC_FEATURES
        )
    ]
)


# ============================================================
# RANDOM FOREST CLASSIFIER
# ============================================================

random_forest = RandomForestClassifier(

    n_estimators=100,

    max_depth=10,

    min_samples_split=5,

    min_samples_leaf=2,

    class_weight="balanced",

    random_state=42,

    n_jobs=-1
)


# ============================================================
# COMPLETE PIPELINE
# ============================================================

model = Pipeline(
    steps=[

        (
            "preprocessor",
            preprocessor
        ),

        (
            "model",
            random_forest
        )
    ]
)


# ============================================================
# TRAIN / TEST SPLIT
# ============================================================

print("\n")
print("=" * 60)
print("TRAIN / TEST SPLIT")
print("=" * 60)


X_train, X_test, y_train, y_test = train_test_split(

    X,
    y,

    test_size=0.20,

    random_state=42,

    stratify=y
)


print("\nTotal transactions :", len(X))

print("Training transactions:", len(X_train))

print("Testing transactions :", len(X_test))


# ============================================================
# TRAIN RANDOM FOREST
# ============================================================

print("\n")
print("=" * 60)
print("TRAINING RANDOM FOREST")
print("=" * 60)

print("\nTraining model...")

model.fit(
    X_train,
    y_train
)

print("Training completed successfully.")


# ============================================================
# PREDICTIONS
# ============================================================

print("\nRunning predictions on unseen test data...")

y_pred = model.predict(
    X_test
)


# ============================================================
# METRICS
# ============================================================

accuracy = accuracy_score(
    y_test,
    y_pred
)

precision = precision_score(
    y_test,
    y_pred,
    zero_division=0
)

recall = recall_score(
    y_test,
    y_pred,
    zero_division=0
)

f1 = f1_score(
    y_test,
    y_pred,
    zero_division=0
)


# ============================================================
# PERFORMANCE
# ============================================================

print("\n")
print("=" * 60)
print("RANDOM FOREST PERFORMANCE")
print("=" * 60)

print(
    f"\nAccuracy  : {accuracy:.4f} "
    f"({accuracy * 100:.2f}%)"
)

print(
    f"Precision : {precision:.4f} "
    f"({precision * 100:.2f}%)"
)

print(
    f"Recall    : {recall:.4f} "
    f"({recall * 100:.2f}%)"
)

print(
    f"F1 Score  : {f1:.4f} "
    f"({f1 * 100:.2f}%)"
)


# ============================================================
# CONFUSION MATRIX
# ============================================================

cm = confusion_matrix(
    y_test,
    y_pred
)


print("\n")
print("=" * 60)
print("CONFUSION MATRIX")
print("=" * 60)

print(cm)


# ============================================================
# TRUE / FALSE VALUES
# ============================================================

if cm.shape == (2, 2):

    tn, fp, fn, tp = cm.ravel()

    print("\nTrue Negative  (TN):", tn)

    print(
        "False Positive (FP):",
        fp
    )

    print(
        "False Negative (FN):",
        fn
    )

    print(
        "True Positive  (TP):",
        tp
    )


# ============================================================
# CLASSIFICATION REPORT
# ============================================================

print("\n")
print("=" * 60)
print("CLASSIFICATION REPORT")
print("=" * 60)

print(
    classification_report(

        y_test,

        y_pred,

        target_names=[
            "Legitimate",
            "Fraud"
        ],

        zero_division=0
    )
)


# ============================================================
# CONFUSION MATRIX GRAPH
# ============================================================

disp = ConfusionMatrixDisplay(

    confusion_matrix=cm,

    display_labels=[
        "Legitimate",
        "Fraud"
    ]
)

disp.plot()

plt.title(
    "Random Forest - Confusion Matrix"
)

plt.tight_layout()

plt.show()


# ============================================================
# FINAL INFORMATION
# ============================================================

print("\n")
print("=" * 60)
print("EVALUATION COMPLETED")
print("=" * 60)

print("\nDataset used:")
print(DATA_PATH)

print("\nThe model was evaluated only on")
print("the 20% unseen test data.")

print("\nThis evaluation is suitable for")
print("reporting Random Forest performance.")