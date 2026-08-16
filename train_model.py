import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
import joblib


# --------------------------------------------------
# 1. Load dataset
# --------------------------------------------------

DATA_FILE = "data/transactions.csv"

df = pd.read_csv(DATA_FILE)

print("\nDataset loaded successfully!")
print("Rows:", len(df))
print("Columns:", len(df.columns))


# --------------------------------------------------
# 2. Select ML features
# --------------------------------------------------

features = [
    "amount",
    "location",
    "merchant_category",
    "transactions_last_hour",
    "international_transaction"
]

target = "is_fraud"

X = df[features]
y = df[target]


# --------------------------------------------------
# 3. Split dataset
# --------------------------------------------------

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)


print("\nTraining samples:", len(X_train))
print("Testing samples:", len(X_test))


# --------------------------------------------------
# 4. Preprocessing
# --------------------------------------------------

numeric_features = [
    "amount",
    "transactions_last_hour",
    "international_transaction"
]

categorical_features = [
    "location",
    "merchant_category"
]

preprocessor = ColumnTransformer(
    transformers=[
        (
            "numeric",
            StandardScaler(),
            numeric_features
        ),
        (
            "categorical",
            OneHotEncoder(
                handle_unknown="ignore"
            ),
            categorical_features
        )
    ]
)


# --------------------------------------------------
# 5. Random Forest
# --------------------------------------------------

model = RandomForestClassifier(
    n_estimators=100,
    random_state=42,
    class_weight="balanced"
)


# --------------------------------------------------
# 6. Create ML pipeline
# --------------------------------------------------

pipeline = Pipeline(
    steps=[
        ("preprocessor", preprocessor),
        ("model", model)
    ]
)


# --------------------------------------------------
# 7. Train
# --------------------------------------------------

print("\nTraining Random Forest...")

pipeline.fit(X_train, y_train)

print("Training completed!")


# --------------------------------------------------
# 8. Evaluate
# --------------------------------------------------

predictions = pipeline.predict(X_test)

print("\n========== CLASSIFICATION REPORT ==========")

print(
    classification_report(
        y_test,
        predictions
    )
)


print("\n========== CONFUSION MATRIX ==========")

print(
    confusion_matrix(
        y_test,
        predictions
    )
)


# --------------------------------------------------
# 9. Save model
# --------------------------------------------------

joblib.dump(
    pipeline,
    "fraud_model.pkl"
)

print("\nModel saved as:")
print("fraud_model.pkl")