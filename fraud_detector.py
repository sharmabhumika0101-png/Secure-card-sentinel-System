import joblib
import pandas as pd

from gmail_alert import send_fraud_alert


MODEL_FILE = "fraud_model.pkl"

model = joblib.load(MODEL_FILE)


def detect_fraud(transaction):

    features = pd.DataFrame([{
        "amount": transaction["amount"],
        "location": transaction["location"],
        "merchant_category": transaction["merchant_category"],
        "transactions_last_hour": transaction["transactions_last_hour"],
        "international_transaction": transaction[
            "international_transaction"
        ]
    }])

    prediction = model.predict(features)[0]

    probabilities = model.predict_proba(features)[0]

    fraud_probability = probabilities[1] * 100

    return prediction, fraud_probability


def process_transaction(transaction, card):

    prediction, fraud_probability = detect_fraud(
        transaction
    )

    print("\n========================================")
    print("        TRANSACTION ANALYSIS")
    print("========================================")

    print(
        f"Transaction ID: {transaction['transaction_id']}"
    )

    print(
        f"Card: ****{card['card_number'][-4:]}"
    )

    print(
        f"Amount: ₹{transaction['amount']:.2f}"
    )

    print(
        f"Location: {transaction['location']}"
    )

    print(
        f"Merchant: {transaction['merchant_category']}"
    )

    print(
        f"Fraud Probability: {fraud_probability:.2f}%"
    )

    if prediction == 1:

        print("\n🚨 FRAUD DETECTED")

        print("Sending Twilio alert...")

        send_fraud_alert(
            card_last4=card["card_number"][-4:],
            amount=transaction["amount"],
            location=transaction["location"],
            risk_score=fraud_probability
        )

        print("🚨 Alert process completed.")

    else:

        print("\n✅ TRANSACTION APPROVED")


if __name__ == "__main__":

    from card_generator import generate_demo_card
    from transaction_generator import generate_transaction

    card = generate_demo_card("CC0001")

    transaction = generate_transaction(
    card,
    "TX_TEST_001",
    suspicious=False
)

    process_transaction(
        transaction,
        card
    )